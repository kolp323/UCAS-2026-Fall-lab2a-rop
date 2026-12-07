# 05 · ret2libc2

- **实验层次**：基础
- **实验文件**：二进制 `ret2libc2` ｜ 源码 `ret2libc.c` ｜ 验证脚本 [exp_ret2libc2.py](exp_ret2libc2.py)
- **保护基线**：`i386-32-little | Partial RELRO | No Canary | NX enabled | No PIE (0x8048000)`
- **当前状态**：已完成验证

## 1. 题目定位与机制分析

- **代码缺陷**：`main()` 中 `gets(buf1)` 存在栈缓冲区溢出；相较于 `ret2libc1`，本样本保留了 `gets@plt` 与 `system@plt`，但不再包含预置的只读字符串常量。
- **机制要点**：
  - 由于未开启 PIE，位于 `.bss` 段的全局数组 `buf2` 拥有固定的可读写地址（`0x0804a080`）。
  - 本实验用于理解 **IA-32 两次函数调用串联与栈帧平衡**：先调用 `gets@plt` 将参数字符串写入固定地址 `buf2`，随后借助 1 参数栈清理片段（`pop ebx ; ret`）弹出栈上的旧参数，再衔接后续对 `system@plt` 的调用。

## 2. 静态与动态信息采集

### 2.1 编译保护检查

```bash
checksec ./ret2libc2
```

<img src="paste_image/2026-12-03-15-40-32.png" width="68%">

*图 5-1：`ret2libc2` 的 `checksec` 检查结果（32 位动态链接、无 Canary、开启 NX、无 PIE）。*

### 2.2 查询 PLT 函数入口与栈平衡片段

```bash
objdump -d -j .plt ./ret2libc2 | grep -E '<(gets|system)@plt>:'
ROPgadget --binary ./ret2libc2 --only 'pop|ret'
```

<img src="paste_image/2026-12-03-16-18-36.png" width="68%">

*图 5-2：`.plt` 反汇编结果，确认 `gets@plt = 0x08048460`、`system@plt = 0x08048490`。*

<img src="paste_image/2026-12-03-16-21-20.png" width="68%">

*图 5-3：`ROPgadget` 检索结果，选用 `0x0804843d : pop ebx ; ret` 作为单参数栈清理片段。*

### 2.3 GDB 确认 `buf1` 到 Saved `EIP` 偏移

```bash
gdb -q ./ret2libc2
# (gdb) b main
# (gdb) r
# (gdb) disass main
# (gdb) b *0x080486ba
# (gdb) c
# (gdb) info reg ebp
# (gdb) p/x &buf1
```

<img src="paste_image/2026-12-03-17-05-08.png" width="68%">

*图 5-4：GDB 在 `0x080486ba`（`call gets@plt`）处测得 `ebp = 0xffffaa48`、`&buf1 = 0xffffa9dc`，偏移为 `0x70`（`112` 字节）。*

### 2.4 实测参数汇总

| 关键项 | 获取方式 | 实测值 |
| --- | --- | --- |
| `buf1` 到 Saved `EIP` 偏移 | GDB `0xffffaa48 - 0xffffa9dc + 4` | `0x70`（`112` 字节） |
| `gets@plt` 地址 | `objdump -d -j .plt` | `0x08048460` |
| `system@plt` 地址 | `objdump -d -j .plt` | `0x08048490` |
| 全局变量 `buf2` 地址 | `.bss` 符号核对（见脚本） | `0x0804a080` |
| 栈平衡片段（`pop ebx ; ret`） | `ROPgadget` | `0x0804843d` |

## 3. 实验验证与结果记录

脚本 [exp_ret2libc2.py](exp_ret2libc2.py) 采用了可复用的显式栈清理方案（`[gets@plt] -> [pop ebx; ret] -> [buf2] -> [system@plt] -> [占位返回地址] -> [buf2]`），并在注释中对比了省略清理片段的单参串联方案。在本题目录下运行验证：

```bash
python3 exp_ret2libc2.py
```

<img src="paste_image/2026-12-03-20-55-54.png" width="68%">

*图 5-5：`exp_ret2libc2.py` 运行验证截图，两阶段调用衔接正常并输出当前用户（`kolp`）。*

> **验收备忘**：
> - 如需在报告中补全 `.bss` 地址来源截图，可补充一条 `nm ./ret2libc2 | grep buf2` 输出（当前脚本中已正确使用 `0x0804a080`）。

## 4. 防护机理与实验小结

- **两种 32 位函数串联布局的对比**：
  - **显式清理方案（本实验采用）**：在首个单参函数后接 `pop reg; ret` 弹出其参数，使栈指针恢复对齐后再进入第二个函数，结构清晰且可扩展到多次连续调用。
  - **隐式复用法**：仅在连续两次单参调用且复用参数栈槽时可行（将第二次调用入口作为第一次的返回地址），泛化能力受限。
- **防护思考**：移除程序内敏感字符串常量并不能从根本上消除风险，只要存在固定可写数据区（无 PIE）与栈溢出（无 Canary），外部输入仍可动态写入所需数据。
