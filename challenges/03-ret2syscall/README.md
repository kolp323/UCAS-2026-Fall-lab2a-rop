# 03 · ret2syscall (rop)

- **实验层次**：基础
- **实验文件**：二进制 `rop` ｜ 源码 `rop.c` ｜ 验证脚本 [exp_ret2syscall.py](exp_ret2syscall.py)
- **保护基线**：`i386-32-little | Partial RELRO | No Canary | NX enabled | No PIE (0x8048000)`
- **当前状态**：已完成验证

## 1. 题目定位与机制分析

- **代码缺陷**：`main()` 中 `gets(buf)` 存在栈缓冲区溢出；样本为 32 位静态链接程序，体积较大，包含大量标准库代码片段以及只读字符串 `"/bin/sh"`。
- **机制要点**：程序开启了 NX 且没有现成的 `system()` 函数，无法直接跳转已有高层封装或执行栈上代码。本实验通过组合静态链接代码段中的寄存器控制片段（`pop ...; ret`）与 32 位系统调用入口（`int 0x80`），验证 **IA-32 Linux 系统调用 ABI**（`eax` 传调用号，`ebx`/`ecx`/`edx` 依次传前三个参数）及基础 ROP 链工作原理。

## 2. 静态与动态信息采集

### 2.1 编译保护检查

```bash
checksec ./rop
```

<img src="paste_image/2026-12-03-15-19-54.png" width="68%">

*图 3-1：`rop` 的 `checksec` 检查结果（32 位静态链接、无 Canary、开启 NX、无 PIE 基址 `0x08048000`）。*

### 2.2 检索字符串与指令片段

依次查询目标字符串偏移、寄存器 `pop; ret` 片段及 `int 0x80` 指令地址：

```bash
strings -tx ./rop | grep "/bin/sh"
ROPgadget --binary ./rop --only 'pop|ret' | grep -E 'pop eax|pop ebx|pop ecx|pop edx'
ROPgadget --binary ./rop --only 'int' | grep '0x80'
```

<img src="paste_image/2026-12-03-15-24-36.png" width="68%">

*图 3-2：`strings -tx ./rop` 查得 `"/bin/sh"` 的**文件偏移**为 `0x76408`（结合加载基址 `0x08048000`，对应虚拟地址为 `0x08048000 + 0x76408 = 0x080be408`）。*

<img src="paste_image/2026-12-03-15-22-14.png" width="68%">

*图 3-3：`ROPgadget` 检索 32 位寄存器弹出片段，定位到 `0x080bb196 : pop eax ; ret` 与 `0x0806eb90 : pop edx ; pop ecx ; pop ebx ; ret`。*

<img src="paste_image/2026-12-03-15-23-34.png" width="68%">

*图 3-4：`ROPgadget` 查得系统调用指令地址 `0x08049421 : int 0x80`。*

### 2.3 GDB 确认栈帧偏移

在 `main()` 与 `call gets`（`0x08048e96`）处断下，读取 `EBP` 与 `&buf` 地址：

```bash
gdb -q ./rop
# (gdb) b main
# (gdb) r
# (gdb) disass main
# (gdb) b *0x08048e96
# (gdb) c
# (gdb) info reg ebp
# (gdb) p/x &buf
```

<img src="paste_image/2026-12-03-16-55-36.png" width="68%">

*图 3-5：GDB 实测 `ebp = 0xffffaa78`、`&buf = 0xffffaa0c`，计算得 `buf` 到 Saved `EIP` 偏移为 `0x70`（`112` 字节）。*

### 2.4 实测参数汇总

| 关键项 | 获取方式 | 实测值 |
| --- | --- | --- |
| `buf` 到 Saved `EIP` 偏移 | GDB `0xffffaa78 - 0xffffaa0c + 4` | `0x70`（`112` 字节） |
| `pop eax ; ret` 地址 | `ROPgadget` | `0x080bb196` |
| `pop edx ; pop ecx ; pop ebx ; ret` 地址 | `ROPgadget` | `0x0806eb90` |
| `int 0x80` 地址 | `ROPgadget` | `0x08049421` |
| `"/bin/sh"` 虚拟地址 | `LOAD` 段基址 `0x08048000` + 文件偏移 `0x76408` | `0x080be408` |

## 3. 实验验证与结果记录

```bash
python3 ./exp_ret2syscall.py
```

<img src="paste_image/2026-12-07-12-19-28.png" width="68%">

*图 3-6：`exp_ret2syscall.py` 运行验证截图，修正字符串虚拟地址为 `0x080be408` 后成功完成系统调用并输出目录列表。*

> **排错记录**：`strings -tx` 输出的 `76408` 为 ELF 文件内偏移而非加载虚拟地址，需加上 `PT_LOAD` 基址 `0x08048000` 得到 `0x080be408`（或使用 `ROPgadget --binary ./rop --string '/bin/sh'` 直接检索虚拟地址）。

## 4. 防护机理与实验小结

- **静态链接带来的指令片段膨胀**：静态链接将整个标准库打包进可执行文件，使可用 `pop; ret` 与 `int 0x80` 片段数量急剧增加，显著扩大代码复用攻击面。
- **缓解思路**：生产环境优先采用动态链接，并配合 **PIE + ASLR** 随机化代码段地址、启用 **Stack Canary** 与 **CFI（控制流完整性）** 校验间接跳转目标。
