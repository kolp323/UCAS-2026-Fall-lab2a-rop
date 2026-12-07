# 08 · SROP (smallest)

- **实验层次**：高级
- **实验文件**：二进制 `smallest`（408 字节纯汇编 ELF，无外部共享库） ｜ 验证脚本 [exp_srop.py](exp_srop.py)
- **保护基线**：`amd64-64-little | No RELRO | No Canary | NX enabled | No PIE (0x400000)`
- **当前状态**：已完成验证

## 1. 题目定位与机制分析

- **程序特征**：`smallest` 是一个极简的 64 位无 libc 静态 ELF 程序，仅包含 2 个程序头（`PT_LOAD` 与 `PT_GNU_STACK`）和 6 条汇编指令，不存在 `pop` 类通用寄存器加载片段，也没有标准库导出函数。
- **核心机制（Linux 信号恢复与 `rt_sigreturn`）**：
  - 在 Linux x86-64 信号处理流程中，内核投递信号前会将用户态寄存器上下文（`ucontext_t` / `sigcontext`）保存在用户栈上；信号处理函数结束后通过系统调用 `rt_sigreturn`（调用号 `15`）通知内核从当前用户栈顶读取该结构体并一次性恢复 `rax`, `rdi`, `rsi`, `rdx`, `rsp`, `rip` 等全部寄存器。
  - 由于内核默认不单独保存该信号帧的状态校验标记，当程序存在栈溢出、具备 `syscall` 指令且可通过 `read()` 返回值影响 `rax` 时，即可在极少指令条件下观察全寄存器上下文切换。

## 2. 静态与动态信息采集

### 2.1 编译保护与 ELF 程序头检查

```bash
checksec --file=./smallest
readelf -l ./smallest
```

<img src="paste_image/2026-12-06-23-42-10.png" width="68%">

*图 8-1：`smallest` 的 `checksec` 检查结果（64 位、无 RELRO、无 Canary、开启 NX、无 PIE 基址 `0x400000`）。*

<img src="paste_image/2026-12-06-23-42-39.png" width="68%">

*图 8-2：`readelf -l ./smallest` 输出，可见入口地址为 `0x4000b0`，`LOAD` 段总大小仅 `0xc1` 字节（`R E`），`GNU_STACK` 权限为 `RW`。*

### 2.2 完整反汇编程序代码段

```bash
objdump -d -M intel ./smallest
```

<img src="paste_image/2026-12-06-23-42-57.png" width="68%">

*图 8-3：`smallest` 完整 `.text` 反汇编，全程序仅包含 6 条指令：`xor rax, rax` → `mov edx, 0x400` → `mov rsi, rsp` → `mov rdi, rax` → `syscall`（`0x4000be`）→ `ret`（`0x4000c0`）。*

### 2.3 GDB 入口单步与初始栈地址观察

```bash
gdb -q ./smallest
# (gdb) starti
# (gdb) x/10i $rip
# (gdb) x/8gx $rsp   # 建议按 8 字节十六进制查看栈内容
```

<img src="paste_image/2026-12-06-23-44-14.png" width="68%">

*图 8-4：GDB 在入口 `0x4000b0` 断下后的指令与栈区地址观察（`$rsp = 0x7fffffffba70`；注：图中第二条命令误输入为 `x/10i $rsp`，报告汇总时建议留意或补截 `x/8gx $rsp`）。*

### 2.4 实测参数汇总

| 关键项 | 获取方式 | 实测值 |
| --- | --- | --- |
| 程序入口（`start_addr`） | `readelf -l` / `objdump -d` | `0x4000b0` |
| 跳过 `xor rax, rax` 的偏移入口 | `objdump -d` | `0x4000b3` |
| `syscall` 指令地址 | `objdump -d` | `0x4000be` |
| 64 位 `rt_sigreturn` 系统调用号 | Linux x86-64 ABI | `15`（`0xf`） |
| 实测获取到的运行时栈地址示例 | `exp_srop.py` 阶段一输出 | `0x7ffcf7192e50` |
| 信号帧与后续数据偏移 | 脚本实测打印 | `frame_len = 0x140`，`binsh_off = 0x140`，`argv_off = 0x148`，`envp_off = 0x158` |

## 3. 实验验证与结果记录

脚本 [exp_srop.py](exp_srop.py) 分阶段完成运行时栈址读取与信号帧上下文切换验证，并在 WSL2 Linux 6.6 环境下实测运行：

```bash
python3 exp_srop.py
```

<img src="paste_image/2026-12-07-11-00-47.png" width="68%">

*图 8-5：`exp_srop.py` 运行验证截图，成功读取运行时栈地址 `0x7ffcf7192e50`、完成信号帧上下文切换并输出目录文件列表。*

> **验收备忘**：
> - 目录下残留调试产物 `trace.log`，在最终打包前请确认是否删除以保持源码目录整洁。

## 4. 防护机理与实验小结

- **机制总结**：与依赖大量代码片段的传统 ROP 不同，SROP 仅需 `syscall` 指令与可控的 `rax` 即可借助操作系统内核的信号返回路径完成整套寄存器状态切换，在极简二进制下依然具有代表性。
- **防护与缓解思路**：
  - **内核侧**：对信号帧引入完整性校验（如 Signal Frame Canary / 内核态记录挂起信号计数，拒绝无对应信号投递记录的 `rt_sigreturn` 请求）；
  - **硬件与编译器侧**：启用 **ASLR + PIE** 隐藏固定代码与栈地址，配合 **Intel CET 影子栈（Shadow Stack）** 校验函数返回地址一致性。
