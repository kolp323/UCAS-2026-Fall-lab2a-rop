# 《软件与系统安全》实验 2A 报告：基于栈溢出的 ROP 机理分析与二进制防护研究

| 项目 | 填写内容 |
| --- | --- |
| **课程名称** | 软件与系统安全（中国科学院大学 UCAS） |
| **实验模块** | 实验 2A：基于栈溢出的 ROP 利用与防护（Linux x86 / x86-64） |
| **姓名 / 学号** | `[待填入：姓名]` / `[待填入：学号]` |
| **开源代码仓库** | `[待填入：GitHub / Gitee / GitLab 完整仓库链接]` |
| **实验环境** | WSL2 Ubuntu 22.04 LTS（Kernel 6.6.87.2 / glibc 2.35 / ASLR=2） |
| **报告版本与日期** | Draft v1.0（基线核验、源码与防护分析完成；实测运行截图待学生复现后补充）— 2026-11-30 |

---

## 1. 实验目的、范围与课程规范核对

### 1.1 实验目的

本实验围绕 Linux 平台下经典的栈溢出与返回导向编程（Return-Oriented Programming, ROP）安全问题展开，旨在通过由浅入深的 8 个典型教学样例（基础 6 题 + 中级 1 题 + 高级 1 题），深入理解以下核心系统安全机制：

1. **ELF 可执行文件结构与动态装入过程**：理解代码段（`.text`）、只读数据段（`.rodata`）、数据段（`.data`/`.bss`）、程序头（`PT_LOAD`、`PT_GNU_STACK`）以及动态链接表（`.plt`/`.got`/`.got.plt`）的组织方式。
2. **现代操作系统的虚拟内存布局与调用约定**：对比 IA-32（cdecl 栈传参）与 x86-64（System V AMD64 寄存器传参）的函数栈帧结构，厘清控制数据（Saved EBP/RBP、返回地址）与局部用户数据共享同一栈空间所引发的结构性安全风险。
3. **二进制编译/链接与内核级防护机制的演进逻辑**：系统剖析 RELRO、Stack Canary、NX/DEP、ASLR、PIE、`_FORTIFY_SOURCE`、Seccomp 以及硬件影子栈（Intel CET）的防御原理、失效边界与协同加固最佳实践。

### 1.2 实验范围与伦理授权边界

- **实验范围**：覆盖课程原始课件《实验 2A & 2B 讲解》（2026/11/26 版，第 1–75 页）规定的 6 道基础 ROP 样例（`ret2text`、`ret2shellcode`、`ret2syscall`、`ret2libc1`、`ret2libc2`、`ret2libc3`），以及按课件第 5 页要求在 CTF-wiki 中级与高级章节中分别选取的 1 道中级样例（`ret2csu` — `hitcon-level5`）与 1 道高级样例（`SROP` — `360春秋杯 smallest`）。实验 2B（堆利用）另行独立完成。
- **合规边界**：全部二进制与源码均取自课程指定的公开离线教学题库（`ctf-wiki/ctf-challenges`），仅在本地隔离的 WSL2 Ubuntu 22.04 非特权环境中用于教学分析与验证，严禁触及任何外部系统或非授权目标。

### 1.3 原始课件提交规范核对结论

对照原始课件第 2–5 页，已逐字核实以下交付基线：

- **提交命名**：顶层目录严格命名为 `姓名_学号_EX2A`（确认前缀为「姓名」），内含源码目录 `姓名_学号_ex2A_src`、演示视频 `姓名_学号_ex2A_play.mp4` 及实验报告 `姓名_学号_ex2A_report.pdf`（或 `.docx`）；最终提交包**无需 README**，所有说明与 Git 开源仓库链接均写入本报告。
- **压缩与截止要求**：仅使用**未加密 ZIP** 压缩，于北京时间 `2026 年 12 月 10 日 23:55` 前提交至课程网站；开源仓库可在提交后设为公开（Public）。

---

## 2. 实验环境基线与核心理论基础

### 2.1 实验环境与工具链实测清单

通过自动化环境核验脚本（`scripts/verify-env.sh`）在本地 WSL2 Ubuntu 22.04 中采集的真实基线如下：

| 维度 / 工具 | 实测版本 / 状态 | 说明与兼容性备注 |
| --- | --- | --- |
| 操作系统与内核 | Ubuntu 22.04 LTS / `Linux 6.6.87.2-microsoft-standard-WSL2 x86_64` | 宿主机 Windows，隔离教学子系统 |
| ASLR 配置 | `/proc/sys/kernel/randomize_va_space = 2` | 完整随机化（栈、堆、mmap/共享库） |
| glibc 运行库 | `Ubuntu GLIBC 2.35-0ubuntu3.11` | 32 位 `/lib32/libc.so.6` 与 64 位 `/lib/x86_64-linux-gnu/libc.so.6` 均就绪 |
| 编译器 | `gcc 11.4.0`（含 `gcc-multilib`） | 实测 `gcc -m32` 编译 32 位 ELF (`Intel 80386`) 通过 |
| 调试与分析工具 | `gdb 12.1`、`checksec v2.4.0`、`ROPgadget v7.7`、`pwntools 4.15.1`、`binutils` | `ROPgadget`/`pwn` 位于 `~/.local/bin` |
| 可选增强插件 | `pwndbg` / `one_gadget`：**未安装（非必需）** | 经复核记录为未安装，原生工具链已满足本实验全部需求 |

### 2.2 Linux 进程虚拟内存布局与冯·诺伊曼弱点

在经典的 32 位 Linux 进程虚拟地址空间（0x00000000 ~ 0xFFFFFFFF）中，低 3 GB 为用户空间、高 1 GB 为内核空间。用户空间自低地址向高地址依次排布：

```text
高地址 0xFFFFFFFF ┌──────────────────────────────────────┐
                  │           Kernel Space (1GB)         │  用户态不可访问
       0xC0000000 ├──────────────────────────────────────┤
                  │      Stack (向低地址增长, ASLR)       │  局部变量 / Saved EBP / 返回地址
                  │                  ↓                   │
                  │    Memory Mapping (mmap / libc.so)   │  动态共享库 (ASLR 随机基址)
                  │                  ↑                   │
                  │       Heap (向高地址增长, ASLR)       │  malloc 动态分配区
                  ├──────────────────────────────────────┤
                  │   .bss (未初始化全局/静态变量, RW)     │  如 buf2[100]
                  │   .data (已初始化全局变量, RW)        │
                  │   .rodata (只读常量, R)               │  如 "/bin/sh" 字面量
       0x08048000 │   .text / .plt (程序代码, R-X)        │  No PIE 时固定基址
低地址 0x00000000 └──────────────────────────────────────┘
```

正如课件第 7 页所剖析，冯·诺伊曼体系结构将指令与数据存储于统一地址空间，带来了两个深层安全根源：
1. **数据与指令界限模糊**：若缺乏硬件级页权限隔离（W^X / NX），写入数据区或栈区的字节流可被 CPU 直接取指执行；
2. **数据与控制流元数据混居**：在 x86/x86-64 栈帧设计中，用户可控的局部数组缓冲区（如 `char buf[100]`）与函数返回地址（Saved EIP/RIP）紧邻存放于同一线性栈区，一旦出现无边界写入，控制流便面临被覆写劫持的风险。

### 2.3 五大二进制安全防护机制对比矩阵

| 防护机制 | 英文全称 | 防护阶段 | 核心防御机理 | 主要局限 / 绕过前提 |
| --- | --- | --- | --- | --- |
| **NX / DEP** | No-eXecute | 编译 + CPU/MMU | 标记栈、堆、数据段内存页不可执行，强制代码与数据分离（W^X） | 无法阻止复用已有可执行代码段（ROP / ret2libc / SROP） |
| **Stack Canary** | 栈金丝雀 | 编译 + 运行时 | 在局部变量与 Saved EBP/返回地址之间插入随机校验值，函数返回前校验是否被修改 | 存在格式化字符串/越界读导致 Canary 泄漏、或非连续任意写时可被绕过 |
| **ASLR** | Address Space Layout Randomization | 操作系统内核 | 进程加载时随机化栈、堆及共享库（`libc`）基址，增加地址预测难度 | 页内低 12 位偏移不变；若主程序未开 PIE 或存在信息泄漏则随机化失效 |
| **PIE** | Position Independent Executable | 编译/链接 + 内核 | 将主程序 `.text`/`.plt`/`.got`/`.bss` 同样编译为位置无关代码，配合 ASLR 全地址随机化 | 仍受信息泄漏漏洞威胁；部分架构存在轻微性能开销 |
| **RELRO** | Relocation Read-Only | 链接 + 动态链接器 | Partial RELRO 保护 `.dynamic`/`.got`；Full RELRO 启动时立即解析所有符号并将 `.got.plt` 设为只读 | Full RELRO 可防 GOT 覆写，但不能防止读取 GOT 实现 libc 地址泄漏 |

---

## 3. 贯穿式样例分析：8 道 ROP 题的演化脉络与保护评估

### 3.1 8 道样例实测属性总览（真实 `checksec` / SHA256 基线）

| 编号 | 层次 | 样例名称 | 架构 / 链接 | RELRO | Canary | NX | PIE | 目标文件 SHA256（前 16 位） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EX2A-01 | 基础 | `ret2text` | i386 / 动态 | Partial | 无 | **开启** | 无 (`0x8048000`) | `edf54bc12bb24c98` |
| EX2A-02 | 基础 | `ret2shellcode` | i386 / 动态 | Partial | 无 | **新内核开启** (`GNU_STACK RWE`) | 无 (`0x8048000`) | `ef0b9645c0c5609d` |
| EX2A-03 | 基础 | `ret2syscall` (`rop`) | i386 / 静态 | Partial | 无 | **开启** | 无 (`0x8048000`) | `d0886c2165237b99` |
| EX2A-04 | 基础 | `ret2libc1` | i386 / 动态 | Partial | 无 | **开启** | 无 (`0x8048000`) | `c5603c89e49279a6` |
| EX2A-05 | 基础 | `ret2libc2` | i386 / 动态 | Partial | 无 | **开启** | 无 (`0x8048000`) | `dbad0d8698945060` |
| EX2A-06 | 基础 | `ret2libc3` | i386 / 动态 | Partial | 无 | **开启** | 无 (`0x8048000`) | `f3683777aae2eb28` |
| EX2A-07 | 中级 | `ret2csu` (`level5`) | amd64 / 动态 | Partial | 无 | **开启** | 无 (`0x400000`) | `16c4c3a872b2cf50` |
| EX2A-08 | 高级 | `SROP` (`smallest`) | amd64 / 静态 | 无 | 无 | **开启** | 无 (`0x400000`) | `a8d58b7f5d884af5` |

> **贯穿演化主线（How 比 What 更重要）**：这 8 道题并非孤立的解题技巧集合，而是构成了一条严密的**约束递增演化链**——从程序内现成目标代码（`ret2text`），到无目标代码但存在可执行数据区（`ret2shellcode`），再到开启 NX 后利用静态代码片段调用内核中断（`ret2syscall`），继而过渡到动态链接库调用、栈帧传参、多函数栈平衡与运行时信息泄漏对抗 ASLR（`ret2libc1 → 2 → 3`），最终跃升至 64 位寄存器传参受限下的运行时启动代码复用（`ret2csu`）与极简二进制下的内核信号帧上下文复用（`SROP`）。

---

### 3.2 基础 ROP 样例逐题解析（EX2A-01 ~ EX2A-06）

#### 3.2.1 EX2A-01：`ret2text` — 栈溢出与代码段复用起点

- **赛题条件与源码缺陷**：`ret2text.c` 在 `main()` 中分配 `char buf[100]` 后调用 `gets(buf)`，产生无界栈溢出；同文件 `secure()` 函数虽未在主流程调用且带 `rand()` 校验，但其 `.text` 代码段包含现成的 `system("/bin/sh")` 调用。二进制关闭了 Canary 与 PIE，仅开启 NX。
- **核心机理分析**：在 IA-32 函数尾声 `leave; ret` 执行时，`ret` 会直接将栈帧上方保存的返回地址加载进 `EIP`。由于缺乏 Stack Canary 检测且主程序为 No PIE，`.text` 中目标代码片段地址恒定不变；NX 仅阻止在栈上执行代码，并不阻止控制流转向程序自身合法的 `.text` 段。
- **防护与局限**：将 `gets()` 替换为 `fgets(buf, sizeof(buf), stdin)` 可根除溢出入口；编译期开启 `-fstack-protector-strong -fPIE -pie` 即使存在越界写也能阻断控制流劫持。
- **实测验证记录**：`[待学生独立复现后补充：脚本路径、GDB 栈偏移验证与真实终端运行截图]`（详见 `challenges/basic/01-ret2text/notes.md`）。

#### 3.2.2 EX2A-02：`ret2shellcode` — RWX 内存权限与现代内核 NX 演进

- **赛题条件与源码缺陷**：`ret2shellcode.c` 移除了 `system()`，但定义了位于 `.bss` 段的全局数组 `char buf2[100]`，并在 `gets(buf)` 溢出后通过 `strncpy(buf2, buf, 100)` 将输入前 100 字节复制到 `buf2`。
- **核心机理与本机新内核深度观察**：通过 `readelf -l` 实测可见，该 ELF 的 `PT_GNU_STACK` 标志为 **`RWE`**。在旧版 Linux 内核中，该标志会触发 `READ_IMPLIES_EXEC` 行为，使 `.bss`（`buf2`）同时具备读写执行权限（`rwxp`），违背 W^X 原则。但在本机 WSL2 的 **Linux 6.6.87** 内核上，`pwn checksec` 明确给出 **`NX enabled on new kernels`** 提示——现代内核（Linux 5.8+）已收紧对 `READ_IMPLIES_EXEC` 的处理，不再默认将 `.bss`/`.data` 自动提升为可执行段。这一实测差异生动展示了操作系统内核本身如何随时间演进并压缩历史遗留二进制的攻击面。
- **防护与局限**：链接阶段严禁使用 `-z execstack`，始终保持数据段与栈区不可执行（W^X），从硬件页表层彻底终结传统代码注入。
- **实测验证记录**：`[待学生独立复现后补充：GDB info proc mappings 权限截图、实际运行记录及与旧内核行为的实测对照]`（详见 `challenges/basic/02-ret2shellcode/notes.md`）。

#### 3.2.3 EX2A-03：`ret2syscall` — 开启 NX 后的代码复用与系统调用边界

- **赛题条件与源码缺陷**：`rop.c` 仅含全局字符串 `char *shell = "/bin/sh"` 与栈上 `gets(buf)`，既无 `system()` 又开启了 NX；但实测文件体积高达 **735,740 字节**（`statically linked` 静态链接），导致 `.text` 可执行段包含海量标准库指令片段。
- **核心机理分析**：在 IA-32 Linux 下，用户态通过设置寄存器（`eax` 为系统调用号，如 `execve` 对应 `0xb`；`ebx`/`ecx`/`edx` 依次为前三个参数）并触发 `int 0x80` 陷入内核态完成受控操作。ROP 的本质是在开启 NX 后不再注入新指令，而是把栈指针 `esp` 转化为“程序计数器”，串联 `.text` 段中原本存在的短小 `ret` 结尾指令片段完成寄存器赋值与系统调用触发。
- **防护与局限**：静态链接会极大扩大 gadget 供给面；工程上应优先动态链接、启用 PIE + Canary + Seccomp-BPF（限制非必要系统调用），并在现代硬件平台推进 Intel CET 影子栈（Shadow Stack）部署以从根本上校验返回地址完整性。
- **实测验证记录**：`[待学生独立复现后补充：ROPgadget 检索记录与本地终端运行截图]`（详见 `challenges/basic/03-ret2syscall/notes.md`）。

#### 3.2.4 EX2A-04：`ret2libc1` — cdecl 栈帧传参与动态库 PLT 入口

- **赛题条件与源码缺陷**：`ret2libc1.c` 为 32 位动态链接程序，`.rodata` 含 `"/bin/sh"` 字符串，`secure()` 中调用 `system("shell!?")`（引入了 `system@plt`），`main()` 含 `gets(buf1)`。
- **核心机理分析**：IA-32 cdecl 约定通过栈传递参数——正常 `call` 指令压入返回地址后，被调函数总是将 `[esp]` 视为返回地址、将 `[esp + 4]` 视为第 1 个参数。即使系统开启 ASLR（值为 2），由于主程序为 No PIE，其 `.plt` 与 `.rodata` 地址固定，动态链接器可在运行时自动完成 `system@plt` 到随机化 `libc` 真实地址的解析。
- **实测验证记录**：`[待学生独立复现后补充：checksec/符号分析与真实终端运行截图]`（详见 `challenges/basic/04-ret2libc1/notes.md`）。

#### 3.2.5 EX2A-05：`ret2libc2` — 多函数串联与两种栈平衡方案对比

- **赛题条件与源码缺陷**：`ret2libc.c` 移除了 `"/bin/sh"` 字符串常量，仅保留 `.bss` 段的 `char buf2[100]`、`system@plt` 与 `gets(buf1)`。
- **两种设计思路横向对比（How > What）**：当程序缺少现成参数字符串时，可先复用输入函数将数据写入具备 `RW` 权限的固定 `.bss` 地址（注意：写入的是参数数据而非指令，因此不受 NX 限制），再衔接调用目标函数。在 IA-32 cdecl 下，两次连续调用涉及栈平衡问题，课件 P53–P58 给出了两种典型方案对比：

| 对比维度 | 方案 A：显式清栈（`pop <reg>; ret`） | 方案 B：返回地址直连复用 |
| --- | --- | --- |
| **栈平衡机制** | 用单次 `pop` 指令等效实现 `add esp, 4`，弹出第一个函数的参数后再进入第二个函数 | 将第二个函数入口直接作为第一个函数的返回地址，使第一个函数的参数充当第二个函数的占位返回地址 |
| **Gadget 依赖** | 需要主程序内存在合适的 `pop <reg>; ret` 片段 | 无需额外清栈 gadget，控制链更紧凑 |
| **可扩展性** | 高，可推广至任意参数个数与多阶段长链 | 低，仅适用于两函数参数数量匹配且无需后续优雅返回的收尾场景 |

- **防护启示**：单纯从二进制中删除敏感字符串无法消除风险；必须开启 PIE 使 `.bss`/`.plt` 随机化并消除栈溢出源头。
- **实测验证记录**：`[待学生独立复现后补充：方案 A 与方案 B 各自运行日志与截图]`（详见 `challenges/basic/05-ret2libc2/notes.md`）。

#### 3.2.6 EX2A-06：`ret2libc3` — PLT/GOT 延迟绑定与信息泄漏对抗 ASLR

- **赛题条件与源码缺陷**：`ret2libcGOT.c` 进一步移除了 `system()` 调用（替换为 `puts()`），主程序中既无 `system@plt` 也无 `"/bin/sh"`，仅保留 `gets(buf1)` 溢出与普通输出函数。
- **核心机理分析**：动态链接库（PIC）在开启 ASLR 后每次加载基址都会变化，Linux 采用 **PLT + GOT 延迟绑定** 机制在函数首次调用时通过 `_dl_runtime_resolve` 将真实共享库函数地址写入 `.got.plt`。由于 ASLR 仅随机化页对齐基址而不改变库内符号相对偏移，只要在 No PIE 条件下通过输出函数读取已解析的 GOT 表项（如 `__libc_start_main@got`）并重新回到程序入口（如 `_start`），即可按 $\text{libc\_base} = \text{addr}_{\text{runtime}}(f) - \text{offset}_{\text{libc}}(f)$ 精确算出运行期 `libc` 基址。
- **Ubuntu 22.04 适配与盲盒反思**：本机 32 位运行库为 `/lib32/libc.so.6`（glibc 2.35），符号偏移与旧版系统不同；在无法直接获取目标机 `libc.so` 的真实场景中，往往需要结合多个泄漏函数的低 12 位页内偏移进行库指纹比对（如 `LibcSearcher`）或采用 `DynELF` 动态符号解析，但二者均面临指纹库覆盖不全或易受网络/过滤机制阻断的局限。
- **RELRO 防护边界**：Full RELRO 将 `.got.plt` 设为只读，可彻底阻断 GOT 覆写攻击，但**无法阻止读取 GOT 内容实现信息泄漏**；因此防止信息泄漏必须依赖 PIE + 消除越界读/写。
- **实测验证记录**：`[待学生独立复现后补充：两阶段泄漏地址计算日志与真实终端截图]`（详见 `challenges/basic/06-ret2libc3/notes.md`）。

---

### 3.3 进阶 ROP 样例深度解析（EX2A-07 & EX2A-08）

#### 3.3.1 EX2A-07（中级 ROP）：`ret2csu`（`hitcon-level5`，x86-64）

- **选题与分类核实**：严格取自 CTF-wiki `medium-rop` 章节（备选登记 `ret2reg`），为 64 位动态链接 ELF（`level5`，8,696 字节），开启 NX，关闭 Canary 与 PIE，Partial RELRO。
- **源码缺陷剖析**：`level5.c` 仅 15 行，头部显式使用 `#undef _FORTIFY_SOURCE` 关闭编译期边界强化，并在 `vulnerable_function()` 中用 `read(STDIN_FILENO, buf, 512)` 向仅 128 字节的栈数组写入数据。
- **架构跃迁与 `__libc_csu_init` 机理**：从 32 位进入 64 位 System V AMD64 ABI 后，前 6 个参数改由寄存器 `rdi`/`rsi`/`rdx`/`rcx`/`r8`/`r9` 传递。极小的动态链接二进制往往缺少直接控制 `rdx` 的独立 gadget；而 glibc 2.34 之前自动静态链接进主程序的启动初始化函数 `__libc_csu_init` 恰好包含两段可复用代码块：一段可一次性弹出 `rbx/rbp/r12/r13/r14/r15`，另一段将其中寄存器转发至 `edi/rsi/rdx` 并通过 `call qword ptr [r12 + rbx*8]` 发起间接调用。
- **glibc 2.35 演进对比（重要工程发现）**：
  1. 预编译的 `level5` 因编译时已将 `__libc_csu_init` 静态打入自身 `.text`，因此在 Ubuntu 22.04 下仍保留该结构；
  2. 但若使用 Ubuntu 22.04 自带的 `gcc 11.4` + `glibc 2.35` 重新编译 `level5.c`，新二进制已彻底不再包含 `__libc_csu_init`（glibc 2.34 起将该逻辑迁入 `libc_start_main_impl`），从工具链层面直接消除了这一经典万能 gadget；
  3. 此外，x86-64 glibc 2.35 下 `system()` 内部使用 `movaps` SSE 指令，对 `rsp` 具有严格的 **16 字节对齐** 约束。
- **实测验证记录**：`[待学生独立复现后补充：反汇编关键地址确认、本机 glibc 2.35 偏移核对与真实终端截图]`（详见 `challenges/medium/07-ret2csu-level5/notes.md`）。

#### 3.3.2 EX2A-08（高级 ROP）：`SROP`（`360春秋杯 smallest`，x86-64）

- **选题与分类核实**：严格取自 CTF-wiki `advanced-rop` 章节（备选登记 `ret2dlresolve` / `2015 XDCTF pwn200`），为仅 **408 字节** 的纯静态 x86-64 汇编 ELF（`smallest`），开启 NX，无 Canary/PIE/RELRO，完全不依赖外部 libc。
- **核心机理：无状态信号恢复机制**：面对仅有数条汇编指令、几乎找不到任何常规寄存器 gadget 的极简程序，SROP（Sigreturn Oriented Programming）利用了 Linux 内核信号处理机制的设计特性——当进程执行 `rt_sigreturn` 系统调用（x86-64 调用号 `rax = 15`）时，内核并不校验此前是否真实投递过信号，而是直接从当前用户态栈顶读取一个完整的 **Signal Frame（`ucontext_t`）** 并一次性恢复几乎全部 CPU 寄存器（含 `rip`、`rsp`、`rdi`、`rsi`、`rdx` 及代码段选择子 `cs = 0x33`）。结合 `read` 系统调用返回值等于读入字节数的特性，在极小代码面内即可实现任意寄存器上下文重载与栈迁移。
- **纵深防御讨论**：SROP 揭示了操作系统 ABI 层面的潜在风险；除源头防溢出（Canary + 边界校验）与地址随机化（PIE + ASLR）外，更深层次的缓解手段包括 Seccomp-BPF 精细系统调用白名单（阻断高危 `execve`）、内核态 Signal Frame 完整性校验，以及 Intel CET 硬件级影子栈保护。
- **实测验证记录**：`[待学生独立复现后补充：ASLR 下栈地址泄漏验证与 SROP 上下文切换实测终端截图]`（详见 `challenges/advanced/08-srop-smallest/notes.md`）。

---

## 4. 防护机制横向对比与安全工程方法论（Best Practice）

### 4.1 攻击演化与对应防御失效分析总结

| 阶段 | 样例代表 | 核心制约条件 | 本质依赖的薄弱环节 | 最有效的精准防御措施 |
| --- | --- | --- | --- | --- |
| 阶段 1 | `ret2text` | 开启 NX | `gets()` 无界写 + No Canary + No PIE + 内置敏感调用 | 安全函数 `fgets` + Canary + PIE |
| 阶段 2 | `ret2shellcode` | 无现成敏感调用 | `GNU_STACK = RWE` 破坏 W^X 原则 | 禁止 `-z execstack` + 现代内核 NX 收紧 |
| 阶段 3 | `ret2syscall` | 开启 NX 且无 `system()` | 静态链接暴露海量 gadgets + No PIE + 无系统调用限制 | 动态链接 + PIE + Seccomp-BPF + CET |
| 阶段 4 | `ret2libc1 / 2` | 动态链接、缺目标字符串 | No PIE 固定 `.plt`/`.bss` + cdecl 栈帧可伪造 | PIE + Canary + 最小符号导入 |
| 阶段 5 | `ret2libc3` | 无 `system@plt` + ASLR=2 | No PIE 下 GOT 可读导致 libc 基址泄漏 | PIE + 防信息泄漏 + Full RELRO（防写） |
| 阶段 6 | `ret2csu` | 64 位多寄存器传参受限 | `#undef _FORTIFY_SOURCE` + 旧 crt 残留 `__libc_csu_init` | 开启 `_FORTIFY_SOURCE=2` + 升级 glibc ≥ 2.34 + CET |
| 阶段 7 | `SROP` | 408 B 极简二进制无常规 gadget | 内核 `rt_sigreturn` 无状态恢复用户态 Signal Frame | 边界检查 + Seccomp-BPF + 硬件影子栈 |

### 4.2 面向生产环境的二进制安全 Best Practice

结合本实验 8 个样例的源码剖析与现代 Linux 发行版安全基线，总结出四层纵深防御最佳实践：

1. **安全编码层（根除源头）**：严禁使用 `gets`/`strcpy`/`sprintf` 等无界接口，统一改用带显式长度上限的 `fgets`/`snprintf` 并校验 `read()` 的长度参数与 `sizeof(buf)` 一致性；高安全场景优先采用内存安全语言（如 Rust）。
2. **编译器与链接器加固层（默认全开）**：在 GCC/Clang 构建系统中强制启用完整硬化标志组合：
   ```text
   -O2 -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fPIE -pie -Wl,-z,relro,-z,now -Wl,-z,noexecstack -fcf-protection=full
   ```
   并在 CI/CD 流水线中引入 `checksec` 自动化门禁，拒绝未达标二进制发布。
3. **运行库与内核环境层（缩减攻击面）**：持续跟进上游 glibc（≥2.34 移除 `__libc_csu_init`）与 Linux 主线内核（≥5.8 收紧 `READ_IMPLIES_EXEC`），保持系统 `ASLR = 2`，为关键服务配置 `seccomp-bpf` 与最小权限容器沙箱。
4. **验证与审计流程层（可追溯交付）**：所有安全测试严格限定于隔离教学或授权环境，保留完整的版本哈希（SHA256）、编译参数、`checksec` 快照与输入→输出证据链，确保每一次修复与验证均可复现、可审计。

---

## 5. 结论、局限与待补实测项说明

### 5.1 实验总结

通过系统剖析从 `ret2text` 到 `SROP` 共 8 道递进式样例的 C 源码、ELF 保护属性与体系结构机理，我们完整验证了一个核心安全结论：**不存在“银弹式”的单一二进制防护机制**。NX 无法阻挡代码复用，ASLR 会在 No PIE 与信息泄漏面前失效，Full RELRO 也仅防写不防读；唯有将安全编码、编译/链接全量加固（Canary + PIE + Full RELRO + FORTIFY + CET）与操作系统隔离（ASLR + W^X + Seccomp）层层叠加，才能构建真正稳健的系统安全防线。

### 5.2 当前版本局限与后续实测补充清单

本版本报告（Draft v1.0）严格遵循事实核验原则：所有环境参数、工具版本、8 个目标文件 SHA256、`checksec`/`readelf` 输出、源码分析及现代内核/glibc 兼容性结论均为本地 WSL Ubuntu 22.04 实测所得，**未虚构任何运行截图或测试结果**。在最终提交前，仍需由学生按课件独立完成以下闭环动作并回填本报告：

1. 在本地 WSL 环境中完成 `EX2A-01` ~ `EX2A-08` 的实际运行验证，将真实终端截图与日志嵌入第 3 节对应小节并更新 `evidence/index.md`；
2. 录制完整演示视频 `姓名_学号_ex2A_play.mp4`（参考 `docs/video-storyboard.md`）；
3. 填入真实姓名、学号与开源 Git 仓库 URL，重新运行 `scripts/export-report.py` 导出最终 PDF/DOCX，并通过 `scripts/package-submission.py` 生成与校验最终未加密 ZIP 包。

---

## 6. 参考资料

1. 刘鹏，《软件与系统安全》实验 2A & 2B 讲解课件（中国科学院大学 UCAS，2026/11/26，本地文件 `实验 2 讲解 2026.pdf`）。
2. CTF-wiki — Linux User-Mode Stack Overflow: Basic ROP (`https://ctf-wiki.org/pwn/linux/user-mode/stackoverflow/x86/basic-rop/`)。
3. CTF-wiki — Medium ROP (`https://ctf-wiki.org/pwn/linux/user-mode/stackoverflow/x86/medium-rop/`)。
4. CTF-wiki — Advanced ROP & SROP (`https://ctf-wiki.org/pwn/linux/user-mode/stackoverflow/x86/advanced-rop/advanced-rop/`)。
5. CTF-wiki Official Challenges Repository (`https://github.com/ctf-wiki/ctf-challenges`)。
6. Randal E. Bryant, David R. O'Hallaron, *Computer Systems: A Programmer's Perspective (CS:APP)*, 3rd Edition（第 7 章链接与第 9 章虚拟内存）。
7. Erik Bosman, Herbert Bos, *Framing Signals — A Return to Portable Shellcode*, IEEE Symposium on Security and Privacy (S&P), 2014（SROP 原始论文）。
8. GNU C Library (glibc) 2.34 Release Notes — Removal of `__libc_csu_init` & startup hardening.
