# EX2A-01 学习记录：`ret2text`（`bamboofox-ret2text`）

## 1. 样例与来源信息

- **编号**：`EX2A-01`（基础 ROP 第 1 题）
- **课程来源**：《软件与系统安全》实验 2A 课件第 17–25 页；CTF-wiki `basic-rop` (`pwn/linux/user-mode/stackoverflow/ret2text/bamboofox-ret2text`)
- **授权与隔离范围**：仅限本地 WSL Ubuntu 22.04 非特权隔离环境中针对课程指定教学样例进行学习分析，不涉及任何外部系统。
- **文件版本与哈希**：
  - 二进制：`ret2text`（9,915 bytes），SHA256 = `edf54bc12bb24c98527541034f447569b432e49433f386ec066b9c8b9435e2c5`
  - C 源码：`ret2text.c`（495 bytes），SHA256 = `5279979a36d3d4c40ae14264f537973c6540a4e95d7c77099c91f0c3147de555`

## 2. 环境与 `checksec` 实测基线

- **环境**：WSL2 Ubuntu 22.04 / `Linux 6.6.87.2-microsoft-standard-WSL2 x86_64` / glibc `2.35` / ASLR = `2`
- **二进制属性**（来自 `evidence/01-ret2text/checksec.txt`）：
  - 格式：`ELF 32-bit LSB executable, Intel 80386, dynamically linked, with debug_info, not stripped`
  - **RELRO**：`Partial RELRO`
  - **Stack Canary**：`No canary found`
  - **NX**：`NX enabled`（`GNU_STACK` 权限为 `RW`，栈不可执行）
  - **PIE**：`No PIE (0x8048000)`（代码段基址固定）

## 3. 源码级缺陷与原理分析

### 3.1 C 源码关键片段（`ret2text.c`）

- `main()` 在栈上分配了固定长度缓冲区 `char buf[100];`（第 21 行），随后直接调用已废弃的不安全标准库函数 `gets(buf);`（第 24 行）。
- 同文件内定义了 `secure()` 函数（第 5–14 行），虽然正常控制流未调用它，且其内部存在 `srand(time(NULL))` + `rand()` 校验，但其中包含 `system("/bin/sh");` 的特权代码片段。

### 3.2 内存布局与控制流风险机理

1. **无界输入导致栈帧破坏**：`gets()` 仅以换行符 `\n` 或 `EOF` 作为终止条件，完全不校验目标缓冲区 `buf[100]` 的容量上限。当输入字节数超过缓冲区及对齐填充区域时，会依次覆盖调用者保存的帧指针（Saved `EBP`）以及 `main()` 的返回地址（Saved `EIP`）。
2. **IA-32 函数调用与返回机制**：函数尾声执行 `leave; ret`（等价于 `mov esp, ebp; pop ebp; ret`），`ret` 指令从栈顶弹出返回地址加载到 `EIP`。在未开启 Stack Canary 的情况下，函数返回前不会检测返回地址是否被篡改。
3. **为何 NX 开启仍存在控制流劫持风险**：NX 仅阻止在数据段/栈上直接执行注入的机器码，但并不会阻止控制流跳转到程序自身 `.text` 代码段中原本就具有执行权限的指令地址（即“Return-to-Text”代码复用思想）；同时由于 **No PIE**，`.text` 段内所有符号地址在每次运行时均保持固定，即使系统开启 ASLR（值为 `2`）也无法随机化主程序代码段。

## 4. 防护机制讨论与工程加固建议

| 防护层面 | 本样例现状 | 失效/风险原因 | 加固方案 |
| --- | --- | --- | --- |
| 代码层 | 使用 `gets(buf)` | C11 标准已移除 `gets`，天生无法限制读取长度 | 替换为 `fgets(buf, sizeof(buf), stdin)` 并显式处理截断与换行；移除无用的调试/后门逻辑 |
| 编译器层（Canary） | 关闭（No Canary） | 覆盖返回地址前无完整性校验 | 编译开启 `-fstack-protector-strong`（在栈帧与 Saved EBP 间插入随机金丝雀值） |
| 编译器/链接层（PIE） | 关闭（No PIE） | 主程序 `.text` 地址固定于 `0x08048000` | 编译开启 `-fPIE -pie`，配合系统 ASLR 随机化主程序基址 |
| 系统层（NX） | 已开启 | 仅阻断数据区执行，无法防止代码段复用 | 需与 Canary + PIE + CFI（控制流完整性）协同形成纵深防御 |

**安全重构示例（核心修复）**：

```c
char buf[100];
if (fgets(buf, sizeof(buf), stdin) != NULL) {
    buf[strcspn(buf, "\n")] = '\0';
}
```

## 5. 观察结论与局限

- **学习结论**：`ret2text` 清晰展示了单一防护（仅 NX）在缺乏 Stack Canary 与 PIE 时的局限性，以及冯·诺伊曼体系下控制数据（返回地址）与用户数据（局部数组）共处于同一栈帧所带来的结构性风险。
- **局限**：该教学场景依赖程序自身 `.text` 段恰好存在目标代码且未启用 PIE/Canary；现实生产程序通常开启全套现代编译保护，不会包含现成的敏感函数片段。

## 6. 课件核对与学生实测记录（待补）

- **课件要求核对**：已对照课件 P4、P17–P25 核实样例来源、栈帧结构与保护项状态。
- **学生实测状态**：`待学生独立复现并填入`
  - 脚本路径：`待填入`
  - 运行日志路径：`evidence/01-ret2text/待填入`
  - 截图 / 录屏编号：`待填入`
  - 学生复核结论与日期：`待复核`
