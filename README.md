# 栈溢出与 ROP 实验（EX2A）

软件与系统安全实验 2A · Linux x86 / x86-64 · WSL2 Ubuntu 22.04（Linux 6.6 / glibc 2.35 / ASLR = 2）

本仓库收录实验 2A 全部 8 个 ELF 二进制样本的动静态分析记录、验证脚本与 LaTeX 实验报告，覆盖从 32 位基础栈溢出（`ret2text`、`ret2shellcode`、`ret2syscall`、`ret2libc1`--`ret2libc3`）到 64 位通用初始化片段（`ret2csu / level5`）及极简纯汇编信号帧恢复（`SROP / smallest`）的完整演进路径。

[实验报告（PDF，14 页）](deliverables/朱首赫_2023K8009906029_ex2A_report.pdf) · [LaTeX 报告源码](deliverables/latex-report/main.tex)

## 实验内容与题目索引

| 编号 | 题目（二进制） | 架构 / 链接 | 核心分析要点 | 脚本与记录 |
| --- | --- | --- | --- | --- |
| 01 | `ret2text` | i386 / 动态 | 16 字节栈对齐偏移实测（112 字节）与 `.text` 片段复用 | [`exp_ret2text.py`](challenges/01-ret2text/exp_ret2text.py) · [记录](challenges/01-ret2text/README.md) |
| 02 | `ret2shellcode` | i386 / 动态 | Linux 5.8+ `READ_IMPLIES_EXEC` 收紧与 `.bss` 页权限双向对照 | [`exp_ret2shellcode.py`](challenges/02-ret2shellcode/exp_ret2shellcode.py) / [`_rwx.py`](challenges/02-ret2shellcode/exp_ret2shellcode_rwx.py) · [记录](challenges/02-ret2shellcode/README.md) |
| 03 | `ret2syscall` (`rop`) | i386 / 静态 | `pop;ret` 片段串联、文件偏移与虚拟地址换算、`int 0x80` | [`exp_ret2syscall.py`](challenges/03-ret2syscall/exp_ret2syscall.py) · [记录](challenges/03-ret2syscall/README.md) |
| 04 | `ret2libc1` | i386 / 动态 | `system@plt` 入口核对与 IA-32 `cdecl` 栈传参 | [`exp_ret2libc1.py`](challenges/04-ret2libc1/exp_ret2libc1.py) · [记录](challenges/04-ret2libc1/README.md) |
| 05 | `ret2libc2` | i386 / 动态 | `gets@plt` 写入 `.bss` 与 `pop ebx; ret` 显式栈平衡 | [`exp_ret2libc2.py`](challenges/05-ret2libc2/exp_ret2libc2.py) · [记录](challenges/05-ret2libc2/README.md) |
| 06 | `ret2libc3` | i386 / 动态 | ASLR=2 下读 `__libc_start_main@got` 推算本机 `libc` 基址 | [`exp_ret2libc3.py`](challenges/06-ret2libc3/exp_ret2libc3.py) · [记录](challenges/06-ret2libc3/README.md) |
| 07 | `ret2csu` (`level5`) | amd64 / 动态 | 64 位 System V ABI、`__libc_csu_init` 三阶段 GOT/`.bss` 间接调用 | [`exp_ret2csu.py`](challenges/07-ret2csu-level5/exp_ret2csu.py) · [记录](challenges/07-ret2csu-level5/README.md) |
| 08 | `SROP` (`smallest`) | amd64 / 无库 | 408 字节纯汇编（6 条指令）、栈址观测与两次 `rt_sigreturn` 切换 | [`exp_srop.py`](challenges/08-srop-smallest/exp_srop.py) · [记录](challenges/08-srop-smallest/README.md) |

> 第 02 题在 Linux 6.6 下默认 `.bss` 页权限为 `rw-p`，原版程序跳转至 `buf2` 会触发 `SIGSEGV (-11)`；同目录提供仅修改偏移 `0xac` 处 1 字节段标志（`RW` → `RWE`）的对照副本 `ret2shellcode_rwx` 用于双向验证。

## 目录结构

```text
lab2a-rop/
├── challenges/
│   ├── 01-ret2text/ ... 08-srop-smallest/   # 每题含目标二进制、C 源码、验证脚本、调试截图与 README.md
├── deliverables/
│   ├── latex-report/                        # XeLaTeX 报告工程（main.tex、sections/、fig/、build.ps1）
│   └── 朱首赫_2023K8009906029_ex2A_report.pdf
└── scripts/
    ├── package-submission.py                # 课程提交包合规打包与校验脚本
    └── verify-env.sh                        # WSL2 运行环境检查脚本
```

## 运行与复现

在 WSL2 Ubuntu 22.04（需已安装 `python3`、`pwntools`、`gdb`、`binutils` 及 32 位运行库 `/lib32/libc.so.6`）下，进入对应题目目录即可直接运行：

```bash
# 示例：运行第 07 题（level5）与第 08 题（smallest）
cd challenges/07-ret2csu-level5 && python3 ./exp_ret2csu.py
cd ../08-srop-smallest && python3 ./exp_srop.py
```

在 Windows 下使用 TeX Live（`xelatex`）重新编译实验报告：

```powershell
.\deliverables\latex-report\build.ps1
```
