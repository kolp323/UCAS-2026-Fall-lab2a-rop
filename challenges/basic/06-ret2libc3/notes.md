# EX2A-06 学习记录：`ret2libc3`

## 1. 样例与来源信息

- **编号**：`EX2A-06`（基础 ROP 第 6 题，`ret2libc` 系列第 3 题，独立核对）
- **课程来源**：《软件与系统安全》实验 2A 课件第 59–71 页；CTF-wiki `basic-rop` (`pwn/linux/user-mode/stackoverflow/ret2libc/ret2libc3`)
- **授权与隔离范围**：仅限本地 WSL Ubuntu 22.04 非特权隔离环境中针对课程指定教学样例进行学习分析。
- **文件版本与哈希**：
  - 二进制：`ret2libc3`（9,937 bytes），SHA256 = `f3683777aae2eb2851f94abd00ebfb9def8eadaeac93fbafb06cbeb274003814`
  - C 源码：`ret2libcGOT.c`（489 bytes），SHA256 = `ab307ccc185064bf7428265d4b61149c737b778985dc95c94fdbf134bdbb0cfd`

## 2. 环境与 `checksec` 实测基线

- **环境**：WSL2 Ubuntu 22.04 / `Linux 6.6.87.2-microsoft-standard-WSL2 x86_64` / glibc `2.35`（`/lib32/libc.so.6`）/ ASLR = `2`
- **二进制属性**（来自 `evidence/06-ret2libc3/checksec.txt`）：
  - 格式：`ELF 32-bit LSB executable, Intel 80386, dynamically linked, with debug_info, not stripped`
  - **RELRO**：`Partial RELRO`
  - **Stack Canary**：`No canary found`
  - **NX**：`NX enabled`（`GNU_STACK = RW`）
  - **PIE**：`No PIE (0x8048000)`

## 3. 源码级缺陷与动态链接（PLT/GOT）及 ASLR 绕过原理解析

### 3.1 C 源码关键片段（`ret2libcGOT.c`）

- 与前两题相比，`secure()` 中连 `system()` 调用也被移除，替换为普通的 `puts("no_shell_QQ");`（第 15 行）；程序中既没有 `system@plt`，也没有 `"/bin/sh"` 字符串；
- `main()` 中依然存在 `char buf1[100];` 与 `gets(buf1);`（第 27 行）。

### 3.2 核心原理：PIC、PLT/GOT 延迟绑定与共享库偏移不变性

1. **为什么需要延迟绑定（Lazy Binding）**：Linux 共享库（如 `libc.so.6`）采用位置无关代码（PIC）编译，在开启 ASLR 后每次加载到进程虚拟地址空间的基址都会变化。为加快程序启动速度，动态链接器采用 **PLT（过程链接表，代码段、只读可执行）** + **GOT（全局偏移表，数据段、存储解析后的真实函数指针）** 机制：
   - 首次调用外部函数时，`func@plt` 经由 `GOT` 初始表项跳转回 `PLT[0]`，压入重定位索引与 `GOT[1]`（`link_map`），调用 `GOT[2]`（`_dl_runtime_resolve`）完成符号查找并把真实地址回填至 `GOT[func]`；
   - 后续调用直接经 `GOT[func]` 跳转至 `libc` 中的真实函数地址。
2. **ASLR 的粒度与偏移不变性**：如课件第 10 页与第 62–71 页指出，ASLR 随机化的是共享库映射的**页对齐基地址**（低 12 位页内偏移不变），而同一版本 `libc.so.6` 内部任意两个符号之间的相对偏移是编译期确定的常数：
   $$\text{libc\_base} = \text{addr}_{\text{runtime}}(f) - \text{offset}_{\text{libc}}(f)$$
   因此，只要程序本身未开启 PIE（使得 `puts@plt` 与某个已解析符号的 `GOT` 地址如 `__libc_start_main@got` 可定位），且输出函数能够读出该 `GOT` 槽位中保存的 4 字节真实指针，再结合返回程序入口（如 `_start` 或 `main`）重新获得输入机会，即可在第二阶段推导同版本 `libc` 内任意符号（如 `system` 与内置字符串）的运行时地址。
3. **Ubuntu 22.04 glibc 版本匹配要点**：本机 32 位运行库为 `/lib32/libc.so.6`（`Ubuntu GLIBC 2.35-0ubuntu3.11`），其函数符号偏移与旧版 Ubuntu 16.04/18.04/20.04 不同；课件第 71 页亦专门反思了“无目标机 `libc.so` 时通过多符号低 12 位特征匹配（如 `LibcSearcher`）或动态解析（`DynELF`）的思路与局限”。

## 4. 防护机制讨论与工程加固建议

| 防护机制 | 作用对象 | 在 `ret2libc3` 中的表现与边界 |
| --- | --- | --- |
| **ASLR (`=2`)** | 堆、栈、`mmap`/共享库基址 | 有效随机化 `libc` 基址，但若主程序未开 PIE 且存在任意读/信息泄漏，单一 ASLR 会因偏移不变性被击穿 |
| **PIE** | 主程序 `.text`/`.plt`/`.got`/`.bss` | 本题关闭（`No PIE`），导致 `PLT` 与 `GOT` 地址暴露；开启 PIE 后，需额外先泄漏主程序地址 |
| **Partial vs Full RELRO** | `.got` / `.got.plt` 写权限 | `Partial RELRO` 允许延迟绑定且 `.got.plt` 可写；`Full RELRO` 在加载期解析全部符号并将整个 GOT 设为只读（可彻底防止 GOT 覆写，但**不能阻止读取 GOT 内容实现信息泄漏**） |
| **Stack Canary + 安全编码** | 栈帧完整性与输入边界 | 在源头阻断 `gets()` 栈溢出，防止进入任何两阶段控制流劫持 |

## 5. 观察结论与局限

- **学习结论**：`ret2libc3` 是基础 ROP 系列的收官与升华，完整串联了 ELF 动态链接、PLT/GOT 延迟绑定、ASLR 随机化原理与信息泄漏（Information Leak）对随机化防御的破坏效应，说明“防止信息泄漏”与“阻止控制流劫持”同等重要。
- **局限**：两阶段利用前提是存在可重入入口（如返回 `_start`/`main`）且准确获知目标环境 `libc` 版本；同时在现代 Full RELRO + PIE + Canary 全开环境下攻击门槛会呈指数级上升。

## 6. 课件核对与学生实测记录（待补）

- **课件要求核对**：已对照课件 P4、P59–P71 及 Notion 任务要求独立核实（与 `ret2libc1`/`ret2libc2` 分别建档）。
- **学生实测状态**：`待学生独立复现并填入`（注意在 WSL Ubuntu 22.04 上对照本机 `/lib32/libc.so.6` 验证符号偏移）
  - 脚本路径：`待填入`
  - 运行日志路径：`evidence/06-ret2libc3/待填入`
  - 截图 / 录屏编号：`待填入`
  - 学生复核结论与日期：`待复核`
