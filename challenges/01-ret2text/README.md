# 01 · ret2text

- **实验层次**：基础
- **实验文件**：二进制 `ret2text` ｜ 源码 `ret2text.c` ｜ 验证脚本 [exp_ret2text.py](exp_ret2text.py)
- **保护基线**：`i386-32-little | Partial RELRO | No Canary | NX enabled | No PIE (0x8048000)`
- **当前状态**：已完成验证

## 1. 题目定位与机制分析

- **代码缺陷**：`main()` 中定义了固定长度的局部字符数组 `char buf[100]`，随后调用不检查输入长度的 `gets(buf)`，当输入超过缓冲区容量时会覆盖栈帧中的旧 `EBP` 与返回地址（Saved `EIP`）。
- **机制要点**：程序开启了 NX（数据不可执行），但未开启 Stack Canary 与 PIE，代码段加载基址固定为 `0x08048000`，且 `.text` 段的 `secure()` 函数内已包含目标调用指令序列。因此本实验用于验证：**在仅开启 NX、未开启 Canary 与 PIE 的条件下，栈溢出仍可复用代码段中的已有指令**。

## 2. 静态与动态信息采集

### 2.1 编译保护检查

```bash
checksec ./ret2text
```

<img src="paste_image/2026-12-03-12-00-51.png" width="68%">

*图 1-1：`ret2text` 的 `checksec` 检查结果（32 位、Partial RELRO、无 Canary、开启 NX、无 PIE，含调试符号）。*

### 2.2 GDB 栈帧布局与偏移测量

在 `main()` 入口及 `gets@plt`（`0x080486ae`）处设置断点，结合反汇编可见 `main()` 开头包含栈对齐指令（`and $0xfffffff0, %esp; add $0xffffff80, %esp`），故实际偏移需以运行时寄存器为准：

```bash
gdb -q ./ret2text
# (gdb) b main
# (gdb) r
# (gdb) disass main
# (gdb) b *0x080486ae
# (gdb) c
# (gdb) info reg ebp
# (gdb) p/x &buf
```

<img src="paste_image/2026-12-03-12-22-21.png" width="68%">

*图 1-2：GDB 反汇编 `main()` 并在 `0x080486ae`（`call gets@plt`）断下，测得 `ebp = 0xffffaa58`、`&buf = 0xffffa9ec`。*

### 2.3 实测参数汇总

| 关键项 | 获取方式 | 实测值 |
| --- | --- | --- |
| `main()` 当前帧 `EBP` | GDB `info reg ebp` | `0xffffaa58` |
| 局部缓冲区 `&buf` 起始地址 | GDB `p/x &buf` | `0xffffa9ec` |
| `buf` 到 Saved `EIP` 精确偏移 | `0xffffaa58 - 0xffffa9ec + 4` | `0x70`（`112` 字节） |
| `.text` 目标指令地址 | `secure()` 反汇编核对 | `0x0804863a` |

## 3. 实验验证与结果记录

基于上述实测参数编写 [exp_ret2text.py](exp_ret2text.py)，在 `01-ret2text` 目录下运行并检查终端回显：

```bash
python3 exp_ret2text.py
```

<img src="paste_image/2026-12-03-12-23-11.png" width="68%">

*图 1-3：`exp_ret2text.py` 运行验证截图，程序按预期跳转并输出当前目录与用户身份（`kolp`）。*

> **验收备忘**：
> - `exp_ret2text.py` 第 4 行残留未使用的 `from tool import finish, start`，建议删去以保证独立运行不依赖 `PYTHONPATH`。
> - `assets/run_log.txt` 当前为早期未完成脚本前的旧日志（88 字节），如需归档纯文本日志可重新运行录制。

## 4. 防护机理与实验小结

- **为何仅开启 NX 无法阻断此类问题**：NX 仅限制堆栈等数据页不可作为指令执行，但本实验跳转目标位于本身具有 `r-xp` 属性的 `.text` 代码段，属于代码复用（Code Reuse），并未在数据区执行代码。
- **编译器栈对齐的影响**：源码中 `buf` 为 100 字节，但因 GCC 在 `main()` 入口插入 16 字节对齐，实际到 Saved `EIP` 的偏移为 `112` 字节而非 `104` 字节，说明动态调试核对栈帧的必要性。
- **有效缓解措施**：开启 **Stack Canary** 可在函数返回前检测返回地址之前的栈破坏；开启 **PIE + ASLR** 可使 `.text` 加载基址随机化，阻止直接使用固定代码地址。
