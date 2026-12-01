# EX2A-03 学习记录：`ret2syscall`（`bamboofox-ret2syscall/rop`）

## 1. 样例与来源信息

- **编号**：`EX2A-03`（基础 ROP 第 3 题）
- **课程来源**：《软件与系统安全》实验 2A 课件第 31–38 页；CTF-wiki `basic-rop` (`pwn/linux/user-mode/stackoverflow/ret2syscall/bamboofox-ret2syscall`)
- **授权与隔离范围**：仅限本地 WSL Ubuntu 22.04 非特权隔离环境中针对课程指定教学样例进行学习分析。
- **文件版本与哈希**：
  - 二进制：`rop`（735,740 bytes），SHA256 = `d0886c2165237b999c74266dae44eeb1e206c7f4deeb25687b20e95b830d86fe`
  - C 源码：`rop.c`（308 bytes），SHA256 = `b293e5e2be2c1d73ffedb2b2e5171122a07ef3a80546c1b2d55147d378f96689`

## 2. 环境与 `checksec` 实测基线

- **环境**：WSL2 Ubuntu 22.04 / `Linux 6.6.87.2-microsoft-standard-WSL2 x86_64` / glibc `2.35` / ASLR = `2`
- **二进制属性**（来自 `evidence/03-ret2syscall/checksec.txt`）：
  - 格式：`ELF 32-bit LSB executable, Intel 80386, statically linked, with debug_info, not stripped`
  - **RELRO**：`Partial RELRO`
  - **Stack Canary**：`No canary found`
  - **NX**：`NX enabled`（`GNU_STACK = RW`）
  - **PIE**：`No PIE (0x8048000)`，代码段（`.text`）体积庞大（`0xa07d9` 字节，约 642 KB）

## 3. 源码级缺陷与原理分析

### 3.1 C 源码关键片段（`rop.c`）

- 全局只读字符串指针 `char *shell = "/bin/sh";`（第 4 行）；
- `main()` 定义局部缓冲区 `char buf[100];`（第 11 行）并调用不安全的 `gets(buf);`（第 15 行）；程序中既没有调用 `system()`，也已开启 NX。

### 3.2 用户态/内核态切换、系统调用约定与代码复用原理

1. **为什么二进制体积高达 735 KB**：该程序采用**静态链接**（`-static`）将大量 C 运行库代码打包进单个 ELF 的可执行段中，这在无意间极大扩充了 `.text` 段中可供复用的短指令序列（gadgets）数量。
2. **Linux IA-32 系统调用约定**：
   - 用户态程序运行在 Ring 3，通过软件中断指令（x86 32 位为 `int 0x80`，x86_64 为 `syscall`）陷入内核态（Ring 0），由内核根据寄存器中的调用号与参数执行受控服务；
   - IA-32 约定：`eax` 存放系统调用号（如 `execve` 为 `11` 即 `0xb`），`ebx`、`ecx`、`edx` 依次传递前三个参数。
3. **代码复用（ROP）绕过 NX 的本质**：尽管 NX 禁止执行栈上数据，但程序自身代码段永远可执行。攻击者在未受保护的栈上排布多个以 `ret` 结尾的代码片段地址及其对应的栈上操作数，每条 `ret` 自动将下一段地址弹出到 `eip` 并将 `esp` 向上推进，从而像“微指令解释器”一样把已有指令拼接成预期逻辑。

## 4. 防护机制讨论与工程加固建议

- **开启 NX 后的残留风险**：NX 彻底阻断了代码注入，但对**控制流劫持 + 代码复用（ROP/JOP）**无能为力；静态链接还会显著放大 gadget 供给面。
- **进阶缓解机制与局限**：
  1. **Stack Canary**：在函数返回前检测栈帧完整性，可在源头阻断基于连续栈溢出的返回地址改写；
  2. **PIE + ASLR**：消除固定代码段地址（`0x08048000`），使攻击者在无信息泄漏前提下无法预知 gadget 绝对地址；
  3. **动态链接 + 最小权限/Seccomp**：优先使用动态链接以缩小程序自身代码面，并结合 `seccomp-bpf` 沙箱禁止进程调用非必需的高危系统调用（如 `execve`）；
  4. **CFI（Control-Flow Integrity）与硬件影子栈（Intel CET Shadow Stack）**：硬件级 Shadow Stack 独立保存合法返回地址并与常规数据栈校验比对，是目前针对 ROP 最具根本性的体系结构级防御之一，但在旧硬件与部分遗留二进制上仍存在部署与兼容局限。

## 5. 观察结论与局限

- **学习结论**：`ret2syscall` 完整体现了 ROP 的核心思想——无需 `system()`、无需可执行栈，仅靠代码段自身片段与内核系统调用接口即可改变程序语义；同时表明“静态链接 + No PIE + No Canary”会大幅放大 ROP 风险。
- **局限**：静态链接程序虽然 gadget 丰富、不依赖外部 libc 版本（因此在 Ubuntu 22.04 下兼容性极佳），但现实中绝大多数 Linux 发行版程序采用动态链接且代码体积较小，往往难以凑齐完整系统调用链，这引出了下一阶段的 `ret2libc`。

## 6. 课件核对与学生实测记录（待补）

- **课件要求核对**：已对照课件 P4、P31–P38 及 Notion 更新后的任务要点核实静态链接与 `checksec` 状态。
- **学生实测状态**：`待学生独立复现并填入`
  - 脚本路径：`待填入`
  - 运行日志路径：`evidence/03-ret2syscall/待填入`
  - 截图 / 录屏编号：`待填入`
  - 学生复核结论与日期：`待复核`
