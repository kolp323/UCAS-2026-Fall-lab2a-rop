# 04 · ret2libc1

- **实验层次**：基础
- **实验文件**：二进制 `ret2libc1` ｜ 源码 `ret2libc1.c` ｜ 验证脚本 [exp_ret2libc1.py](exp_ret2libc1.py)
- **保护基线**：`i386-32-little | Partial RELRO | No Canary | NX enabled | No PIE (0x8048000)`
- **当前状态**：已完成验证

## 1. 题目定位与机制分析

- **代码缺陷**：`main()` 中 `gets(buf1)` 存在栈缓冲区溢出；样本改为动态链接并开启 NX，不再包含静态链接中的大量系统调用片段。
- **机制要点**：程序源码中的 `secure()` 引用了 `system()`，使主程序 `.plt` 中存在固定地址的 `system@plt`，同时 `.rodata` 只读数据段内保留了字符串 `"/bin/sh"`。本实验重点验证 **动态链接 PLT 入口复用** 与 **IA-32 `cdecl` 栈传参约定**（返回后栈顶依次为被调函数的返回地址与第 1 参数）。

## 2. 静态与动态信息采集

### 2.1 编译保护检查

```bash
checksec ./ret2libc1
```

<img src="paste_image/2026-12-03-15-34-25.png" width="68%">

*图 4-1：`ret2libc1` 的 `checksec` 检查结果（32 位动态链接、Partial RELRO、无 Canary、开启 NX、无 PIE）。*

### 2.2 获取 `system@plt` 与 `"/bin/sh"` 地址

```bash
objdump -d -j .plt ./ret2libc1 | grep -E '<system@plt>:'
strings -tx ./ret2libc1 | grep "/bin/sh"
```

<img src="paste_image/2026-12-03-15-35-55.png" width="68%">

*图 4-2：`objdump -d -j .plt` 查得 `system@plt` 入口虚拟地址为 `0x08048460`。*

<img src="paste_image/2026-12-03-15-35-27.png" width="68%">

*图 4-3：`strings -tx ./ret2libc1` 查得 `"/bin/sh"` 的**文件偏移**为 `0x720`（叠加基址 `0x08048000` 后虚拟地址为 `0x08048720`）。*

### 2.3 GDB 确认 `buf1` 到 Saved `EIP` 偏移

```bash
gdb -q ./ret2libc1
# (gdb) b main
# (gdb) r
# (gdb) disass main
# (gdb) b *0x0804867e
# (gdb) c
# (gdb) info reg ebp
# (gdb) p/x &buf1
```

<img src="paste_image/2026-12-03-16-59-29.png" width="68%">

*图 4-4：GDB 在 `0x0804867e`（`call gets@plt`）处测得 `ebp = 0xffffaa38`、`&buf1 = 0xffffa9cc`，偏移为 `0x70`（`112` 字节）。*

### 2.4 实测参数汇总

| 关键项 | 获取方式 | 实测值 |
| --- | --- | --- |
| `buf1` 到 Saved `EIP` 偏移 | GDB `0xffffaa38 - 0xffffa9cc + 4` | `0x70`（`112` 字节） |
| `system@plt` 入口地址 | `objdump -d -j .plt` | `0x08048460` |
| `"/bin/sh"` 虚拟地址 | `LOAD` 段基址 `0x08048000` + 文件偏移 `0x720` | `0x08048720` |

## 3. 实验验证与结果记录

按 IA-32 `cdecl` 约定排列栈帧：`[112 字节填充] + [system@plt] + [占位返回地址] + [参数指针]`，运行 [exp_ret2libc1.py](exp_ret2libc1.py)：

```bash
python3 ./exp_ret2libc1.py
```

<img src="paste_image/2026-12-07-12-20-49.png" width="68%">

*图 4-5：`exp_ret2libc1.py` 运行验证截图，修正字符串虚拟地址为 `0x08048720` 后成功验证并输出目录列表。*

> **排错记录**：`strings -tx` 给出的是文件偏移 `0x720`，加载到内存后需叠加 `PT_LOAD` 基址 `0x08048000` 得到 `0x08048720`（也可用 `ROPgadget --binary ./ret2libc1 --string '/bin/sh'` 直接获取虚拟地址）。

## 4. 防护机理与实验小结

- **对比 `ret2text` 与 `ret2libc1`**：`ret2text` 跳转到已压好参数的 `secure()` 内部指令，无需手动构造参数；`ret2libc1` 直接跳转到 `system@plt`，必须在返回地址上方（高地址侧）显式布置“伪返回地址（4 字节）+ 第 1 参数指针（4 字节）”以符合 `cdecl` 栈帧布局。
- **防护思考**：在未开启 PIE 时，PLT 桩地址与 `.rodata` 字符串地址全部固定，即使开启 ASLR 仅随机化共享库，仍可通过主程序固定 PLT 入口间接触达 `libc` 函数；因此必须同时启用 **PIE + Stack Canary**。
