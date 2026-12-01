# EX2A-07 学习记录（中级 ROP）：`ret2csu`（`hitcon-level5`）

## 1. 样例与选题依据

- **编号**：`EX2A-07`（中级 ROP 选做题）
- **分类依据与来源**：CTF-wiki 中级 ROP 章节 `https://ctf-wiki.org/pwn/linux/user-mode/stackoverflow/x86/medium-rop/`（`ctf-wiki/ctf-challenges`: `pwn/linux/user-mode/stackoverflow/ret2__libc_csu_init/hitcon-level5`）
- **选题理由**：
  1. 题目从前 6 道基础题的 32 位 IA-32 架构跃迁至 **64 位 x86-64（System V AMD64 ABI）**，能够系统对比 32 位栈传参与 64 位寄存器传参（`rdi`/`rsi`/`rdx`）的根本差异；
  2. 体现中级 ROP 的核心思想——当小型动态链接二进制缺乏直接控制第 3 参数寄存器 `rdx` 的孤立 gadget 时，如何理解并评估 GCC 运行时初始化代码 `__libc_csu_init` 引入的通用代码复用面；
  3. **备选兜底题目登记**：若遇不可控环境冲突，备选同属 CTF-wiki `medium-rop` 章节的 `ret2reg`（已预留登记，当前评估 `level5` 与本机环境兼容良好）。
- **授权与隔离范围**：仅限本地 WSL Ubuntu 22.04 非特权隔离环境中针对课程许可的公开教学样例进行学习分析。
- **文件版本与哈希**：
  - 二进制：`level5`（8,696 bytes），SHA256 = `16c4c3a872b2cf50dfead622fee7f2087fe5472882a8179dc67eda7b7c2e7ab6`
  - C 源码：`level5.c`（268 bytes），SHA256 = `561a330fe5c1ac94b94c09d7ef577e7cbbcb1a294800962b7ff943451081e4fb`

## 2. 环境与 `checksec` 实测基线

- **环境**：WSL2 Ubuntu 22.04 / `Linux 6.6.87.2-microsoft-standard-WSL2 x86_64` / glibc `2.35`（`/lib/x86_64-linux-gnu/libc.so.6`）/ ASLR = `2`
- **二进制属性**（来自 `evidence/07-ret2csu-level5/checksec.txt`）：
  - 格式：`ELF 64-bit LSB executable, x86-64, dynamically linked, interpreter /lib64/ld-linux-x86-64.so.2, not stripped`
  - **RELRO**：`Partial RELRO`
  - **Stack Canary**：`No canary found`
  - **NX**：`NX enabled`
  - **PIE**：`No PIE (0x400000)`

## 3. 源码级缺陷与中级 ROP（`ret2csu`）核心机理分析

### 3.1 C 源码关键片段（`level5.c`）

```c
#undef _FORTIFY_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

void vulnerable_function() {
    char buf[128];
    read(STDIN_FILENO, buf, 512);
}

int main(int argc, char** argv) {
    write(STDOUT_FILENO, "Hello, World\n", 13);
    vulnerable_function();
}
```

- **源码缺陷**：`vulnerable_function()` 仅在栈上分配了 128 字节缓冲区 `buf[128]`，却调用 `read(STDIN_FILENO, buf, 512)` 读取最多 512 字节，造成明确的 384 字节栈缓冲区溢出空间；同时源码顶部显式使用 `#undef _FORTIFY_SOURCE` 禁用了编译期对 `read` 缓冲区大小的静态强化检查。

### 3.2 与基础 ROP 的核心差异：64 位传参约束与 `__libc_csu_init` 结构

1. **System V AMD64 ABI 传参规则**：与 32 位 cdecl 全程通过栈传参不同，Linux x86-64 的前 6 个整型/指针参数依次通过寄存器 `rdi`、`rsi`、`rdx`、`rcx`、`r8`、`r9` 传递。因此要调用 `write(1, got_entry, 8)` 或 `read(0, bss_addr, n)` 等三参数函数，仅靠栈上排列参数无法生效，必须同时控制 `rdi`、`rsi`、`rdx`。
2. **`__libc_csu_init` 通用代码段原理**：在 glibc 2.34 之前，几乎所有动态链接 ELF 都会由 C 运行时启动对象（`crt`）静态链接进 `__libc_csu_init` 函数，用于遍历执行初始化构造函数数组。其汇编结构天然包含两段协作代码块：
   - **寄存器加载段**：连续从栈中弹出 `rbx`、`rbp`、`r12`、`r13`、`r14`、`r15` 并返回；
   - **参数转发与间接调用段**：将 `r13`/`r14`/`r15` 的值传递到 `edi`（`rdi` 低 32 位）、`rsi`、`rdx`，随后执行间接调用 `call qword ptr [r12 + rbx*8]`，并比较 `rbx + 1` 与 `rbp`（若相等则跳出循环、顺序滑落至寄存器加载段，实现多轮可控调用）。
3. **Ubuntu 22.04（glibc 2.35）兼容性核查**：
   - **为什么预编译 `level5` 在 Ubuntu 22.04 下依然具备 `__libc_csu_init`**：因为 `__libc_csu_init` 是在编译链接该题目时静态打入主程序 `.text` 段的，不受宿主机运行库升级至 glibc 2.35 的影响；
   - **重要兼容性演进（glibc 2.34+ 的防御进步）**：若在 Ubuntu 22.04 上使用本机 `gcc 11.4` + `glibc 2.35` **重新编译** `level5.c`，会发现新生成的二进制中已经**彻底移除了 `__libc_csu_init`**（glibc 2.34 将初始化循环迁移至 `libc_start_main_impl` 内部）！这是现代 glibc 主动缩减通用 ROP gadget 供给面的典型工程范例，非常适合在报告中做“旧二进制 vs 新编译二进制”对照分析；
   - **64 位 glibc 2.35 栈对齐注意**：在 x86-64 glibc 2.35 下，`system()` 内部会使用 `movaps` 等 SSE 向量指令，要求进入函数时 `rsp` 满足 16 字节对齐（否则触发段错误）。

## 4. 防护机制讨论与工程加固建议

- **源码修复**：移除 `#undef _FORTIFY_SOURCE`，将 `read(STDIN_FILENO, buf, 512)` 修正为 `read(STDIN_FILENO, buf, sizeof(buf))` 并检查返回值；
- **编译与运行库加固**：
  1. 开启 `-D_FORTIFY_SOURCE=2 -O2`：编译器可在编译期直接拦截 `read` 长度大于 `sizeof(buf)` 的越界调用（报错或插入 `__read_chk` 运行期断言）；
  2. 升级至 **glibc ≥ 2.34** 重新编译，从根源消除 `__libc_csu_init` 万能 gadget 攻击面；
  3. 同步启用 `-fstack-protector-strong -fPIE -pie -Wl,-z,relro,-z,now` 以及 Intel CET（IBT 间接分支追踪 + Shadow Stack），同时遏制间接调用 `call [r12+rbx*8]` 与返回地址劫持。

## 5. 观察结论与局限

- **学习结论**：`ret2csu` 揭示了“即使开发者自己的业务代码只有十几行，编译器/运行库自动链接进来的启动样板代码（`crt`）也可能成为高价值的 ROP gadget 源”；同时对比 glibc 2.35 移除 `__libc_csu_init` 的事实，体现了底层工具链持续加固的演进趋势。
- **局限**：`ret2csu` 中的 `call qword ptr [r12 + rbx*8]` 属于二次解引用间接调用（需要指向函数指针的地址而非函数本身，例如 GOT 表项或写入 `.bss` 的函数指针），且 `edi` 赋值仅传递低 32 位，对高 32 位非零的 64 位指针参数存在限制。

## 6. 课件核对与学生实测记录（待补）

- **课件与分类核对**：已确认属于 CTF-wiki `medium-rop` 分类，与基础 6 题和高级题互不重复，且已登记备选题 `ret2reg`。
- **学生实测状态**：`待学生独立复现并填入`（注意在 Ubuntu 22.04 上使用 `/lib/x86_64-linux-gnu/libc.so.6` 核对符号偏移，并留意 16 字节栈对齐）
  - 脚本路径：`待填入`
  - 运行日志路径：`evidence/07-ret2csu-level5/待填入`
  - 截图 / 录屏编号：`待填入`
  - 学生复核结论与日期：`待复核`
