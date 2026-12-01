# EX2A-04 学习记录：`ret2libc1`

## 1. 样例与来源信息

- **编号**：`EX2A-04`（基础 ROP 第 4 题，`ret2libc` 系列第 1 题，独立核对）
- **课程来源**：《软件与系统安全》实验 2A 课件第 39–48 页；CTF-wiki `basic-rop` (`pwn/linux/user-mode/stackoverflow/ret2libc/ret2libc1`)
- **授权与隔离范围**：仅限本地 WSL Ubuntu 22.04 非特权隔离环境中针对课程指定教学样例进行学习分析。
- **文件版本与哈希**：
  - 二进制：`ret2libc1`（9,989 bytes），SHA256 = `c5603c89e49279a685d515b16721a7a219e8c4b99884aa6ae1a7899619389344`
  - C 源码：`ret2libc1.c`（448 bytes），SHA256 = `3fc502d5a318e10d757caf077b979cbff14cead930922796b044134593528d60`

## 2. 环境与 `checksec` 实测基线

- **环境**：WSL2 Ubuntu 22.04 / `Linux 6.6.87.2-microsoft-standard-WSL2 x86_64` / glibc `2.35`（`/lib32/libc.so.6`）/ ASLR = `2`
- **二进制属性**（来自 `evidence/04-ret2libc1/checksec.txt`）：
  - 格式：`ELF 32-bit LSB executable, Intel 80386, dynamically linked, with debug_info, not stripped`
  - **RELRO**：`Partial RELRO`
  - **Stack Canary**：`No canary found`
  - **NX**：`NX enabled`（`GNU_STACK = RW`）
  - **PIE**：`No PIE (0x8048000)`

## 3. 源码级缺陷与动态链接/调用约定原理分析

### 3.1 C 源码关键片段（`ret2libc1.c`）

- 全局定义了 `char *shell = "/bin/sh";`（第 5 行，字符串字面量驻留于 `.rodata` 段）以及 `char buf2[100];`（第 6 行）；
- `secure()` 中调用了 `system("shell!?");`（第 16 行），虽然参数并非 `"/bin/sh"`，但链接器因此为主程序生成了 `system@plt` 与 `system@got.plt` 桩表项；
- `main()` 声明 `char buf1[100];`（第 24 行）并调用 `gets(buf1);`（第 27 行），存在无界栈溢出。

### 3.2 IA-32 cdecl 栈帧约定与 PLT 入口机理

1. **与 `ret2text` 的关键差异**：`ret2text` 代码段中已有现成的 `system("/bin/sh")` 调用指令序列；而 `ret2libc1` 虽然在主程序内同时存在 `system@plt` 入口与 `"/bin/sh"` 字符串常量，但二者并未绑定在一起，需要理解目标函数的参数传递约定。
2. **IA-32 cdecl 参数布局**：32 位 x86 函数默认通过栈传递参数。正常 `call func` 指令会将「下一条指令地址（返回地址）」压栈，因此进入被调函数瞬间，栈顶 `[esp]` 对应返回地址，`[esp + 4]` 对应第 1 个参数。被调函数（如 `libc` 中的 `system`）无法区分自身是通过 `call` 进入还是通过 `ret` 跳转进入，它总是按标准 cdecl 布局从 `[esp + 4]` 读取参数指针。
3. **ASLR 下为何 `system@plt` 仍可直接定位**：虽然系统开启了 ASLR（值为 `2`）使共享库 `libc.so.6` 的加载基址随机化，但主程序为 **No PIE**，其 `.plt` 代码表位于固定地址区间（`0x08048xxx`）；通过 PLT 桩调用动态库函数时，动态链接器会自动完成符号解析与跳转，从而绕过了对 libc 绝对基址的直接依赖。

## 4. 防护机制讨论与工程加固建议

- **Partial RELRO 与 ASLR 的边界**：
  - `Partial RELRO` 仍保留 `.got.plt` 可写以支持延迟绑定；而即使开启系统 ASLR，若主程序未开启 **PIE**，`.plt` 与 `.rodata` 的地址依然是静态可预测的。
  - 若升级为 **Full RELRO**（`-Wl,-z,relro,-z,now`）+ **PIE**（`-fPIE -pie`）+ **Stack Canary**（`-fstack-protector-strong`），并在源码中消除 `gets()` 与非必要外部命令调用，则可同时封堵栈溢出入口与固定地址重用路径。

## 5. 观察结论与局限

- **学习结论**：`ret2libc1` 是理解“通过构造伪造函数调用栈帧向动态库函数传参”的最小范例，衔接了 `ret2text` 与后续更复杂的动态链接利用。
- **局限**：该样例依赖主程序恰好同时导入了 `system@plt` 且在只读数据段留有目标字符串；一旦程序内不再包含目标字符串，就需要转向 `ret2libc2` 的分阶段思路。

## 6. 课件核对与学生实测记录（待补）

- **课件要求核对**：已对照课件 P4、P39–P48 及 Notion 任务要求独立核实（与 `ret2libc2`/`ret2libc3` 分别建档）。
- **学生实测状态**：`待学生独立复现并填入`
  - 脚本路径：`待填入`
  - 运行日志路径：`evidence/04-ret2libc1/待填入`
  - 截图 / 录屏编号：`待填入`
  - 学生复核结论与日期：`待复核`
