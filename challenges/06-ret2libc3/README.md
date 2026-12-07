# 06 · ret2libc3

- **实验层次**：基础
- **实验文件**：二进制 `ret2libc3` ｜ 源码 `ret2libcGOT.c` ｜ 验证脚本 [exp_ret2libc3.py](exp_ret2libc3.py)
- **保护基线**：`i386-32-little | Partial RELRO | No Canary | NX enabled | No PIE (0x8048000)`
- **当前状态**：已完成验证

## 1. 题目定位与机制分析

- **代码缺陷**：`main()` 中 `gets(buf1)` 存在栈缓冲区溢出；与前两题相比，本样本既未内置目标字符串，也未直接引用 `system()`，同时操作系统默认开启 ASLR（`/proc/sys/kernel/randomize_va_space = 2`），共享库 `libc.so.6` 每次运行的加载基址随机化。
- **机制要点**：本实验核心验证 **ELF 动态链接 PLT/GOT 延迟绑定（Lazy Binding）** 与 **ASLR 下共享库基址推算**：
  1. 尽管共享库基址随机，但库内各符号相对基址的偏移固定，且加载基址按 4KB 页对齐（低 12 位恒为 `0x000`）。
  2. 第一阶段借助 `puts@plt` 输出已绑定的 `.got.plt` 表项（如 `__libc_start_main@got`）在运行时的真实内存地址，并返回 `_start` 重入程序。
  3. 用实测运行地址减去本地 `/lib32/libc.so.6` 中该符号的静态偏移，得到本次运行的 `libc_base`，进而推算库内其他符号与字符串的运行时地址并完成第二阶段验证。

## 2. 静态与动态信息采集

### 2.1 编译保护与动态依赖核对

```bash
checksec ./ret2libc3
ldd ./ret2libc3
```

<img src="paste_image/2026-12-03-17-07-15.png" width="68%">

*图 6-1：`ret2libc3` 的 `checksec` 检查结果（32 位动态链接、Partial RELRO、无 Canary、开启 NX、无 PIE）。*

<img src="paste_image/2026-12-04-09-31-31.png" width="68%">

*图 6-2：`ldd ./ret2libc3` 确认运行时依赖本机 32 位共享库 `/lib32/libc.so.6`（本次加载基址示例 `0xf7cde000`，符合 4KB 页对齐特征）。*

### 2.2 实测参数与符号解析方式汇总

| 关键项 | 获取方式 | 实测值 / 解析方式 |
| --- | --- | --- |
| `buf1` 到 Saved `EIP` 偏移 | 栈帧布局测量（`0x6c + 4`） | `0x70`（`112` 字节） |
| 目标 32 位运行库路径 | `ldd ./ret2libc3` | `/lib32/libc.so.6`（glibc 2.35） |
| `puts@plt` / `__libc_start_main@got` / `_start` | `pwntools` `ELF('./ret2libc3')` 自动解析 | 运行时动态读取对应表项 |
| `libc` 符号与字符串偏移 | `pwntools` `ELF('/lib32/libc.so.6')` 自动解析 | 精确匹配本机 glibc 2.35 版本 |

## 3. 实验验证与结果记录

脚本 [exp_ret2libc3.py](exp_ret2libc3.py) 分两阶段执行：
1. 等待提示输出后发送第一阶段数据，经 `puts@plt` 读取 `__libc_start_main@got` 实际地址并返回 `_start`；
2. 解包 4 字节地址计算当前进程 `libc_base` 及目标符号偏移，随后发送第二阶段数据完成验证。

```bash
python3 exp_ret2libc3.py
```

<img src="paste_image/2026-12-04-09-34-14.png" width="68%">

*图 6-3：`exp_ret2libc3.py` 两阶段运行验证截图，同时展示了 `/lib32/libc.so.6` 开启 Canary/PIE/SHSTK/IBT 的现代编译属性与最终目录列举输出。*

> **验收备忘**：
> - `exp_ret2libc3.py` 第 20 行传入了字符串 `"Can you find it !?"`（触发 pwntools `BytesWarning` 提示），建议改为 `b"Can you find it !?"`；第 12 行变量名 `offfset` 有轻微拼写冗余但不影响运行。

## 4. 防护机理与实验小结

- **为何信息读取会使单独的 ASLR 失效**：ASLR 仅随机化各段/共享库的加载基址，不改变同一共享库内部函数的相对距离；一旦通过 GOT 等结构读出任意一个运行时地址，整个共享库地址空间即可被还原。
- **协同防护机制**：**PIE** 可隐藏主程序自身 PLT/GOT 的固定地址，**Stack Canary** 可阻断栈溢出触发阶段一，**Full RELRO** 则在加载期完成全部符号解析并将 GOT 设为只读，防止后续篡改表项。
