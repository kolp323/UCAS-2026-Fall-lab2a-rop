# 02 · ret2shellcode

- **实验层次**：基础
- **实验文件**：原版二进制 `ret2shellcode` ｜ 对照副本 `ret2shellcode_rwx` ｜ 源码 `ret2shellcode.c` ｜ 验证脚本 [exp_ret2shellcode.py](exp_ret2shellcode.py)、[exp_ret2shellcode_rwx.py](exp_ret2shellcode_rwx.py)
- **保护基线**：`i386-32-little | Partial RELRO | No Canary | GNU_STACK RWE（Linux 6.6 下 .bss 默认 rw-p） | No PIE (0x8048000)`
- **当前状态**：已完成验证（含现代内核默认阻断与旧内核权限模拟的双向对照实验）

## 1. 题目定位与机制分析

- **代码缺陷**：`main()` 先通过无边界检查的 `gets(buf)` 读入栈缓冲区 `buf`，随后调用 `strncpy(buf2, buf, 100)` 将前 100 字节复制到位于 `.bss` 段的全局数组 `buf2`。
- **机制要点与内核版本演进差异**：
  - 局部数组 `buf` 位于栈上，在开启 ASLR 时地址会随运行变化；全局变量 `buf2` 位于 `.bss` 段，因未开启 PIE，虚拟地址固定为 `0x0804a080`。
  - 检查原版 `ret2shellcode` 的 ELF 程序头可见：`GNU_STACK` 标记为 `RWE`，但包含 `.bss` 的数据段 `PT_LOAD (0x08049f08)` 仅标记为 `RW`。
  - **早期内核（Linux < 5.8）**：加载含 `GNU_STACK = RWE` 的 32 位 ELF 时会自动启用 `READ_IMPLIES_EXEC`，连带使 `.bss` 所在页（`0x0804a000`）获得 `rwxp` 权限。
  - **现代内核（Linux 5.8+，当前 WSL2 Linux 6.6）**：内核收紧了 `elf_read_implies_exec` 策略，`GNU_STACK = RWE` 仅保留 `[stack]` 可执行，而 `.bss` 严格遵守 `PT_LOAD = RW`（`rw-p`）。本实验通过原版与对照副本双向验证该机制。

## 2. 静态与动态信息采集

### 2.1 GDB 动态测量栈帧偏移与 `buf2` 地址

```bash
gdb -q ./ret2shellcode
# (gdb) b main
# (gdb) r
# (gdb) info reg ebp
# (gdb) p/x &buf
# (gdb) p/x &buf2
```

<img src="paste_image/2026-12-03-15-02-10.png" width="68%">

*图 2-1：GDB 在 `main()` 入口测得 `ebp = 0xffffaa28`、`&buf = 0xffffa9bc`，并确认 `.bss` 全局变量 `&buf2 = 0x0804a080`。*

### 2.2 实测参数与两组对照汇总

| 关键项 | 原版 `ret2shellcode`（Linux 6.6 默认） | 对照副本 `ret2shellcode_rwx`（模拟旧内核 `.bss` 可执行） |
| --- | --- | --- |
| `buf` 到 Saved `EIP` 偏移 | `0x70`（`112` 字节） | `0x70`（`112` 字节，保持一致） |
| 全局变量 `buf2` 地址 | `0x0804a080` | `0x0804a080`（保持一致） |
| 数据段 `PT_LOAD (0x08049f08)` 标志 | `RW`（偏移 `0xac` 为 `6`） | `RWE`（偏移 `0xac` 为 `7`） |
| GDB 实测 `0x0804a000`（`.bss`）页权限 | `rw-p`（不可执行） | `rwxp`（可读可写可执行） |
| GDB 实测 `[stack]` 页权限 | `rwxp` | `rwxp` |
| 实测运行结果 | 触发 `SIGSEGV`（退出码 `-11`，硬件 NX 阻断） | 验证通过，成功输出目录列表 |

## 3. 实验验证与双向对照结果

### 3.1 对照组一：原版 `ret2shellcode`（Linux 6.6 现代内核阻断验证）

在 GDB 中查看原版程序的进程内存映射，确认 `0x0804a000–0x0804b000`（`.bss` 所在页）权限为 `rw-p`，而 `[stack]` 为 `rwxp`：

```bash
gdb -q ./ret2shellcode
# (gdb) b main
# (gdb) r
# (gdb) info proc mappings
```

<img src="paste_image/2026-12-07-12-27-12.png" width="68%">

*图 2-2：原版 `ret2shellcode` 的 `info proc mappings` 输出，明确显示 `0x0804a000`（`.bss`）为 `rw-p`、`[stack]` 为 `rwxp`。*

直接运行 [exp_ret2shellcode.py](exp_ret2shellcode.py)（测试指令段长度 44 字节，小于 `strncpy` 的 100 字节上限）：

```bash
python3 exp_ret2shellcode.py
```

<img src="paste_image/2026-12-07-12-30-31.png" width="68%">

*图 2-3：原版程序在 WSL2 Linux 6.6 下跳转至 `0x0804a080` 时被硬件 NX 拦截，抛出 `exit code -11 (SIGSEGV)`。*

### 3.2 对照组二：副本 `ret2shellcode_rwx`（模拟旧内核 `.bss` 可执行对照）

保留原二进制不动，复制一份副本 `ret2shellcode_rwx` 并仅将数据段 `PT_LOAD` 标志从 `RW` 调整为 `RWE`，以模拟早期内核为 `.bss` 页赋予 `rwxp` 权限的行为，并通过 `readelf -l` 与 GDB `info proc mappings` 核对权限变化：

```bash
readelf -l ./ret2shellcode_rwx | grep -E 'Type|LOAD|GNU_STACK'
gdb -q ./ret2shellcode_rwx
# (gdb) b main
# (gdb) r
# (gdb) info proc mappings
```

<img src="paste_image/2026-12-07-12-29-13.png" width="68%">

*图 2-4：对照副本 `ret2shellcode_rwx` 的程序头与内存映射验证：`0x08049f08` 段为 `RWE`，运行时 `0x0804a000` 页变为 `rwxp`。*

在完全相同的偏移与目标地址下运行对照脚本 [exp_ret2shellcode_rwx.py](exp_ret2shellcode_rwx.py)：

```bash
python3 ./exp_ret2shellcode_rwx.py
```

<img src="paste_image/2026-12-07-12-30-02.png" width="68%">

*图 2-5：对照副本在 `.bss` 具备 `rwxp` 权限时按预期完成验证并输出当前目录列表，与图 2-3 形成清晰对照。*

## 4. 防护机理与实验小结

- **拷贝函数边界约束**：`strncpy(buf2, buf, 100)` 遇 `\x00` 即截断且拷贝上限为 100 字节。
- **NX/DEP 与现代 Linux 内核加固的直观验证**：通过两组对照实验可以看到，在完全相同的代码缺陷与输入下，仅 `.bss` 页的 `x`（可执行）权限位之差就决定了结果（`rw-p` 下触发 `SIGSEGV` vs `rwxp` 下直接执行）。Linux 5.8+ 收紧 `READ_IMPLIES_EXEC` 有效缩小了历史兼容标记带来的风险面，也自然引出后续在开启 NX 条件下转向代码复用（ROP / ret2libc）的分析主线。
