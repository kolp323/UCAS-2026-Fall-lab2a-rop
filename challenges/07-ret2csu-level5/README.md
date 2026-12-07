# 07 · ret2csu (level5)

- **实验层次**：中级
- **实验文件**：二进制 `level5` ｜ 源码 `level5.c` ｜ 验证脚本 [exp_ret2csu.py](exp_ret2csu.py)
- **保护基线**：`amd64-64-little | Partial RELRO | No Canary | NX enabled | No PIE (0x400000)`
- **当前状态**：已完成验证

## 1. 题目定位与机制分析

- **代码缺陷**：`vulnerable_function()` 中定义了 128 字节（`0x80`）的栈缓冲区 `char buf[128]`，却调用 `read(0, buf, 0x200)` 读入最多 512 字节，形成 64 位栈缓冲区溢出。
- **核心架构差异（x86-64 System V ABI）**：64 位程序的前 6 个函数参数通过寄存器依次传递（`rdi`, `rsi`, `rdx`, `rcx`, `r8`, `r9`），而主程序本身常缺少单独设置第 3 参数 `rdx` 的短指令序列。
- **通用初始化代码分析（`__libc_csu_init`）**：早期 GCC/glibc 链接的可执行文件均附带通用初始化函数 `__libc_csu_init`，包含两段互补片段：
  - **片段 1（`0x40061a`）**：连续从栈上恢复 `rbx`, `rbp`, `r12`, `r13`, `r14`, `r15` 并返回；
  - **片段 2（`0x400600`）**：将 `r13 -> rdx`、`r14 -> rsi`、`r15d -> edi`，再间接调用 `call QWORD PTR [r12 + rbx*8]`；当设置 `rbx = 0` 且 `rbp = 1` 时，`add rbx, 1; cmp rbx, rbp` 满足退出条件，自然落入后续栈清理流程。
- **PLT/GOT 间接寻址示意**：由于 `call [r12 + rbx*8]` 采用内存间接寻址，需要传入存放目标函数真实地址的指针位置（如 `.got.plt` 表项或 `.bss` 中写入的函数指针）：

<img src="paste_image/2026-12-06-23-19-50.png" width="68%">

*图 7-1：ELF 动态链接 `.plt` → `.got.plt` → 共享库函数体的两级间接寻址关系示意。*

## 2. 静态与动态信息采集

### 2.1 编译保护检查

```bash
checksec ./level5
```

<img src="paste_image/2026-12-04-09-36-37.png" width="68%">

*图 7-2：`level5` 的 `checksec` 检查结果（64 位小端序、Partial RELRO、无 Canary、开启 NX、无 PIE 基址 `0x400000`）。*

### 2.2 反汇编 `vulnerable_function` 确认栈帧偏移

```bash
objdump -d -M intel ./level5 | grep -B 5 -A 15 "<read@plt>"
```

<img src="paste_image/2026-12-06-22-27-04.png" width="68%">

*图 7-3：`vulnerable_function` 反汇编片段，可见 `lea rax, [rbp-0x80]` 且读入长度为 `edx = 0x200`，因此缓冲区到 Saved `RIP` 的偏移为 `0x80 + 8 = 0x88`（`136` 字节）。*

### 2.3 反汇编 `__libc_csu_init` 获取两段通用片段

```bash
objdump -d -M intel ./level5 | grep -A 35 "<__libc_csu_init>:"
```

<img src="paste_image/2026-12-06-22-46-48.png" width="68%">

*图 7-4：`__libc_csu_init` 关键汇编区间：`0x400600` 负责参数搬运与间接调用，`0x40061a` 负责批量寄存器出栈恢复。*

### 2.4 实测参数汇总

| 关键项 | 获取方式 | 实测值 / 解析方式 |
| --- | --- | --- |
| `buf` 到 Saved `RIP` 偏移 | `objdump` 核对 `rbp - 0x80` + 8 字节 Saved `RBP` | `0x88`（`136` 字节） |
| 片段 1（`pop rbx..r15; ret`） | `objdump -d` | `0x40061a` |
| 片段 2（`mov rdx/rsi/edi; call`） | `objdump -d` | `0x400600` |
| 64 位共享库路径 | `pwntools` `elf_level5.libc` | `/usr/lib/x86_64-linux-gnu/libc.so.6`（glibc 2.35） |
| `write@got` / `read@got` / `.bss` / `main` | `ELF('./level5')` 自动解析 | 运行时动态绑定并核对 |

## 3. 实验验证与结果记录

脚本 [exp_ret2csu.py](exp_ret2csu.py) 将通用调用过程封装为 `csu(r12, r13, r14, r15, ret_addr)`，按三阶段完成验证：
1. **阶段一（基址获取）**：调用 `write(1, write@got, 8)` 输出运行时 64 位 `write` 地址，减去本机 glibc 2.35 符号偏移得到共享库基址与目标函数入口；
2. **阶段二（数据写入）**：调用 `read(0, bss_base, 16)` 将目标函数地址与参数字符串写入 `.bss` 固定地址；
3. **阶段三（间接调用验证）**：通过 `csu(bss_base, 0, 0, bss_base + 8, addr_main)` 完成间接调用验证。

```bash
python3 ./exp_ret2csu.py
```

<img src="paste_image/2026-12-06-23-41-21.png" width="68%">

*图 7-5：`exp_ret2csu.py` 运行验证截图，成功解析 64 位运行库地址（示例 `0x7961018eafc0`）并正常返回目录列举结果。*

## 4. 防护机理与实验小结

- **32 位与 64 位调用约定的差异**：64 位 System V ABI 依赖寄存器传参，促使分析从“栈上压参”转向“控制寄存器加载序列”，同时需要注意 64 位栈的 16 字节对齐约束（`movaps`）以及间接调用指针层级。
- **现代工具链的主动防御演进**：自 **glibc 2.34** 起，上游已移除可执行文件中的通用 `__libc_csu_init` 启动代码，直接从编译器与链接器层面消除了此类通用调用片段；结合 **PIE + Stack Canary + CET（IBT/SHSTK）** 可进一步收紧间接分支安全边界。
