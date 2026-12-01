# EX2A-08 学习记录（高级 ROP）：`SROP`（`360春秋杯 2016/2017 smallest`）

## 1. 样例与选题依据

- **编号**：`EX2A-08`（高级 ROP 选做题）
- **分类依据与来源**：CTF-wiki 高级 ROP 章节 `https://ctf-wiki.org/pwn/linux/user-mode/stackoverflow/x86/advanced-rop/srop/`（`ctf-wiki/ctf-challenges`: `pwn/linux/user-mode/stackoverflow/srop/2016-360春秋杯-srop`）
- **选题理由**：
  1. **代表性强、技术深度高**：SROP（Sigreturn Oriented Programming）完全突破了传统“逐个搜寻 `pop reg; ret` gadget”的范式，直接利用 Linux 内核信号恢复机制（`rt_sigreturn`）一次性重载全部 CPU 寄存器上下文；
  2. **极简构造与环境高兼容性**：`smallest` 仅有 **408 字节**，纯静态汇编编写，无任何外部 libc 依赖，仅与 Linux x86-64 标准系统调用接口（`read`/`write`/`rt_sigreturn`/`execve`）交互，完全规避了 Ubuntu 22.04 glibc 版本差异问题；
  3. **备选兜底题目登记**：若遇特殊内核限制，备选同属 CTF-wiki `advanced-rop` 章节的 `ret2dlresolve`（`2015 XDCTF pwn200`，已预先登记，与中级 `ret2csu` 互不重复）。
- **授权与隔离范围**：仅限本地 WSL Ubuntu 22.04 非特权隔离环境中针对课程许可的公开教学样例进行学习分析。
- **文件版本与哈希**：
  - 二进制：`smallest`（408 bytes，无 C 源码，纯 x86-64 汇编静态 ELF），SHA256 = `a8d58b7f5d884af50ea57c4e2f9b7b61d54493bf7a7a4984a45b99621c618e68`

## 2. 环境与 `checksec` 实测基线

- **环境**：WSL2 Ubuntu 22.04 / `Linux 6.6.87.2-microsoft-standard-WSL2 x86_64` / ASLR = `2`
- **二进制属性**（来自 `evidence/08-srop-smallest/checksec.txt`）：
  - 格式：`ELF 64-bit LSB executable, x86-64, version 1 (SYSV), statically linked, stripped`
  - **RELRO**：`No RELRO`
  - **Stack Canary**：`No canary found`
  - **NX**：`NX enabled`
  - **PIE**：`No PIE (0x400000)`

## 3. 高级控制流机理分析：Linux Signal 与 `rt_sigreturn`（SROP）

### 3.1 `smallest` 极简程序特征

- 与前述基于 C 语言和 glibc 的 7 道题完全不同，`smallest` 体积仅 408 字节，程序体内几乎不存在常规的 `pop rdi/rsi/rdx; ret` 等 gadget，仅包含极短的栈读入（`sys_read`）与 `syscall; ret` 指令结构；因此传统 `ret2syscall` 或 `ret2csu` 在此完全无计可施。

### 3.2 Linux 信号处理与 `rt_sigreturn` 内核机制

1. **正常信号投递与恢复流程**：
   - 当内核向进程投递异步信号时，内核先将当前用户态所有寄存器上下文（`rip`、`rsp`、`rax`、`rdi`、`rsi`、`rdx`、段寄存器 `cs/gs/fs`、`eflags` 等）封装为 **Signal Frame**（`ucontext_t` / `sigcontext`）压入用户态栈中，并布置返回桩指向 `rt_sigreturn` 系统调用；
   - 信号处理函数执行完毕后，进程执行 `rt_sigreturn`（Linux x86-64 系统调用号 `rax = 15`），内核从当前 `rsp` 指向的用户态栈顶直接读取整个 Signal Frame，无条件恢复全部 CPU 寄存器状态并继续执行。
2. **SROP 安全缺陷的本质（无状态内核假设）**：
   - Linux 内核为了简化设计，**默认不记录**此前是否真的投递过信号，也不验证用户态栈上的 Signal Frame 是否确由内核创建；
   - 只要在开启 NX 但缺乏栈完整性/信号帧校验的环境下，进程栈空间可控、且有办法将 `rax` 置为 `15`（例如利用 `read` 系统调用的返回值等于实际读入字节数这一特性）并触发 `syscall`，即可诱导内核把用户栈上构造的数据结构当作合法上下文一次性加载到全部寄存器中（包括 `rip` 与 `rsp`），从而实现与 `ret2syscall` 同等甚至更强的寄存器全控与栈迁移能力。

### 3.3 Ubuntu 22.04 / WSL2 Kernel 6.6 兼容性评估

- Linux x86-64 的 `rt_sigreturn` 系统调用号（`15`）、`ucontext` 结构体字段布局（特别是 `csgsfs` 字段需设置合法的 64 位用户态代码段选择子 `cs = 0x33`）属于长期稳定的内核 ABI，在 WSL2 Linux `6.6.87.2` 上保持兼容；
- 需要注意在开启 ASLR（值为 `2`）的本机环境下，栈地址每次运行都会随机化，因此完整分析必须考虑“先通过 `write`（`rax = 1`）泄漏运行期栈地址，再基于真实栈地址构造上下文帧”的多阶段逻辑，并注意 64 位 `SigreturnFrame` 较大（约 248 字节）所需的输入缓冲区长度约束。

## 4. 防护机制讨论与缓解策略

| 防护 / 缓解机制 | 对 SROP 的防御原理与效果 | 现状与局限 |
| --- | --- | --- |
| **Stack Canary + 输入边界校验** | 在源头阻止栈溢出破坏返回地址，使进程无法劫持至 `syscall` 触发 `rt_sigreturn` | 最直接有效的工程前提 |
| **PIE + ASLR** | 随机化主程序与栈地址，消除固定的 `syscall` 地址与已知栈地址 | 仍需配合防止信息泄漏，否则单次地址泄漏后 ASLR 可被削弱 |
| **Signal Frame Canary / 签名（内核态缓解）** | 在内核生成 Signal Frame 时写入随机密钥或 MAC，执行 `rt_sigreturn` 时校验帧是否确由内核签发 | 理论上可根治伪造 Signal Frame，但受限于历史兼容与性能开销，主线内核长期未默认强制开启 |
| **Seccomp-BPF 沙箱** | 禁止进程调用非必需的系统调用（如禁止 `execve`/`execveat`） | 即使上下文被控制也无法拉起外部进程，但业务确实需要信号处理的程序不能直接禁用 `rt_sigreturn` |
| **Intel CET（Shadow Stack）** | 硬件独立校验返回地址与信号返回完整性 | 现代硬件级强缓解，但需要 CPU、内核与工具链全栈支持 |

## 5. 观察结论与局限

- **学习结论**：`SROP` 展示了代码复用攻击的最高抽象形态之一——当程序内几乎没有可用 gadget 时，操作系统内核自身的上下文切换机制反而成了“通用寄存器加载器”。与 `ret2text` → `ret2syscall` → `ret2libc` → `ret2csu` 一脉相承，完整勾勒出从应用层代码复用、运行库复用、启动代码复用到内核 ABI 复用的演化脉络。
- **局限**：构造伪造 Signal Frame 需要较大的连续可控栈空间（x86-64 约 248 字节以上），且高度依赖能够控制 `rax = 15` 并触达 `syscall` 指令。

## 6. 课件核对与学生实测记录（待补）

- **课件与分类核对**：已确认属于 CTF-wiki `advanced-rop` 分类，与基础 6 题和中级 `ret2csu` 互不重复，且已登记备选题 `ret2dlresolve`。
- **学生实测状态**：`待学生独立复现并填入`
  - 脚本路径：`待填入`
  - 运行日志路径：`evidence/08-srop-smallest/待填入`
  - 截图 / 录屏编号：`待填入`
  - 学生复核结论与日期：`待复核`
