# EX2A-02 学习记录：`ret2shellcode`

## 1. 样例与来源信息

- **编号**：`EX2A-02`（基础 ROP 第 2 题）
- **课程来源**：《软件与系统安全》实验 2A 课件第 26–30 页；CTF-wiki `basic-rop` (`pwn/linux/user-mode/stackoverflow/ret2shellcode/ret2shellcode-example`)
- **授权与隔离范围**：仅限本地 WSL Ubuntu 22.04 非特权隔离环境中针对课程指定教学样例进行学习分析。
- **文件版本与哈希**：
  - 二进制：`ret2shellcode`（9,708 bytes），SHA256 = `ef0b9645c0c5609d88865f831bf2deeb3ab96348ef48fe369f14c8725b17152d`
  - C 源码：`ret2shellcode.c`（297 bytes），SHA256 = `c831146abe95a6ffbbc1d8faf1d2075e5eb2a6401eed2aa4d930979273049b4a`

## 2. 环境与 `checksec` 实测基线

- **环境**：WSL2 Ubuntu 22.04 / `Linux 6.6.87.2-microsoft-standard-WSL2 x86_64` / glibc `2.35` / ASLR = `2`
- **二进制属性**（来自 `evidence/02-ret2shellcode/checksec.txt`）：
  - 格式：`ELF 32-bit LSB executable, Intel 80386, dynamically linked, with debug_info, not stripped`
  - **RELRO**：`Partial RELRO`
  - **Stack Canary**：`No canary found`
  - **NX**：`NX enabled on new kernels`（`pwn checksec` 特别提示！）
  - **Stack / RWX**：`Stack: Executable`，`RWX: Has RWX segments`（`readelf -l` 实测 `GNU_STACK` 标志为 **`RWE`**）
  - **PIE**：`No PIE (0x8048000)`

## 3. 源码级缺陷与内存权限机理分析

### 3.1 C 源码关键片段（`ret2shellcode.c`）

- 全局未初始化数组 `char buf2[100];` 位于 `.bss` 数据段（第 4 行）；
- `main()` 在栈上声明 `char buf[100];`（第 11 行），通过 `gets(buf);`（第 14 行）无界读入数据，再用 `strncpy(buf2, buf, 100);`（第 15 行）将前 100 字节拷贝至全局缓冲区 `buf2`。

### 3.2 内存页权限（`rwx`）分布与段布局差异

1. **代码段 vs 数据段**：按照现代内存保护原则（W^X，Write XOR Execute），`.text` 段应为 `R-X`（只读可执行），而 `.data`、`.bss` 与栈应为 `RW-`（可读写不可执行）。
2. **`GNU_STACK = RWE` 的历史副作用**：当旧版编译器/链接器使用 `-z execstack` 生成 ELF 时，程序头 `PT_GNU_STACK` 标记为 `RWE`。在较早期的 Linux 内核中，加载此类 32 位 ELF 会设置进程 `READ_IMPLIES_EXEC` 标志，导致原本 `RW` 的数据段（如 `.bss` 中的 `buf2`）在运行时内存页也被赋予 `rwxp` 权限。
3. **本机新内核兼容性差异（重要观察）**：实测 `pwn checksec` 明确输出 `NX enabled on new kernels`。在 Linux 5.8+（含本机 WSL2 的 **Linux 6.6.87** 内核）中，内核出于安全加固收敛了 `READ_IMPLIES_EXEC` 行为——`PT_GNU_STACK = RWE` 仅保证栈段可执行，不再默认将 `.bss`/`.data` 也提升为可执行页（具体以运行期 `/proc/<pid>/maps` 或 GDB `vmmap` 实测为准）。这是现代操作系统内核演进对传统代码注入攻击面的直接缓解体现。

## 4. 防护机制讨论与工程加固建议

- **NX / DEP（数据执行保护）的核心机理**：依托 CPU 页表项中的 NX（No-Execute / XD）硬件标志位，在内存管理单元（MMU）层面拒绝指令预取单元从标记为不可执行的数据页取指，一旦控制流跳转至非可执行数据页将立即触发 `SIGSEGV` 段错误，从而从根本上切断「数据被重新解释为机器指令」的经典冯·诺伊曼攻击路径。
- **代码与数据分离（W^X）**：任何内存页都不应同时拥有 `W`（可写）与 `X`（可执行）权限；编译与链接阶段严禁使用 `-z execstack`，应保持默认 `-z noexecstack`。
- **源码与编译加固**：将 `gets(buf)` 改为 `fgets(buf, sizeof(buf), stdin)`，显式保证字符串终止符，并开启 `-fstack-protector-strong -D_FORTIFY_SOURCE=2 -fPIE -pie -Wl,-z,relro,-z,now`。

## 5. 观察结论与局限

- **学习结论**：`ret2shellcode` 揭示了“数据区可执行（RWX）”的极端危险性，也通过本机 Linux 6.6 内核上的 `NX enabled on new kernels` 提示，直观印证了现代内核对 `READ_IMPLIES_EXEC` 的安全收紧。
- **局限**：课件第 26 页亦指出，现实程序中同时存在无保护栈溢出、固定可写可执行段且恰好拷贝用户输入的情形几乎不存在；这也是后续课程引入开启 NX 后的真正 ROP（`ret2syscall`、`ret2libc`）的动因。

## 6. 课件核对与学生实测记录（待补）

- **课件要求核对**：已对照课件 P4、P26–P30 及 Notion 更新后的任务要点核实 `checksec` 与 `GNU_STACK = RWE` 状态。
- **学生实测状态**：`待学生独立复现并填入`（复现时建议同步记录 GDB `info proc mappings` 中 `buf2` 与栈区的实际权限，验证 Linux 6.6 内核差异）
  - 脚本路径：`待填入`
  - 运行日志路径：`evidence/02-ret2shellcode/待填入`
  - 截图 / 录屏编号：`待填入`
  - 学生复核结论与日期：`待复核`
