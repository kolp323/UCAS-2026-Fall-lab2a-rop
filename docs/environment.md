# WSL Ubuntu 22.04 实验环境清单与核验记录

> **复核日期**：2026-11-30  
> **隔离说明**：所有二进制分析与复现均在本地 WSL2 Ubuntu 22.04 非特权用户（`kolp`）下针对课程指定本地离线教学样例执行，不接触外部主机或真实生产环境。

## 1. 系统与内核基线

- **宿主机 OS**：Windows（PowerShell）
- **实验子系统**：WSL2 `Ubuntu-22.04`
- **内核版本**：`Linux 6.6.87.2-microsoft-standard-WSL2 #1 SMP PREEMPT_DYNAMIC x86_64`
- **ASLR 状态**：`/proc/sys/kernel/randomize_va_space = 2`（完整随机化开启）
- **glibc 版本**：`Ubuntu GLIBC 2.35-0ubuntu3.11`
  - 32 位运行库：`/lib32/libc.so.6`
  - 64 位运行库：`/lib/x86_64-linux-gnu/libc.so.6`

## 2. 工具链核验表

| 工具 / 依赖 | 核验状态 | 实际路径 / 版本 | 备注 |
| --- | --- | --- | --- |
| `gcc` / `gcc-multilib` | 已验证 | `/usr/bin/gcc` (`11.4.0`) | `gcc -m32` 编译 32 位 ELF (`Intel 80386`) 通过 |
| `gdb` | 已验证 | `/usr/bin/gdb` (`GNU gdb 12.1`) | 原生调试正常 |
| `python3` | 已验证 | `/usr/bin/python3` (`3.10.12`) | 正常 |
| `pwntools` | 已验证 | `~/.local/bin/pwn` (`4.15.1`) | `import pwnlib; print(pwnlib.__version__)` 输出 `4.15.1` |
| `ROPgadget` | 已验证 | `/home/kolp/.local/bin/ROPgadget` (`v7.7`) | 非登录 shell 需显式加 `export PATH="$HOME/.local/bin:$PATH"` |
| `checksec` | 已验证 | `/usr/bin/checksec` (`v2.4.0`) & `~/.local/bin/checksec` | 正常 |
| `binutils` (`objdump`/`readelf`/`strings`) | 已验证 | `/usr/bin/{objdump,readelf,strings}` | 正常 |
| `git` | 已验证 | `/usr/bin/git` | 正常 |
| `pwndbg` | **未安装（非必需）** | `~/.gdbinit` 不存在 | 经确认保持现状，原生 `gdb` + `pwntools`/`ROPgadget` 已满足全部 8 题需求 |
| `one_gadget` | **未安装（非必需）** | `ruby`/`gem` 已装，未装 `one_gadget` gem | 经确认保持现状，8 道 ROP 题均不依赖 `one_gadget` |

## 3. 已知环境问题与应对策略

1. **pip 升级校验问题**：在 WSL 内执行 `pip install --upgrade pip` 会触发 sha256 校验失败，改为保持现有 pip 直接安装目标包解决。
2. **WSL 输出含 null 字节**：Windows PowerShell 调用 `wsl` 输出偶尔包含 `\0` 字符，处理脚本统一过滤（PowerShell `-replace "`0",""` 或 Linux `tr -d '\0'`）。
3. **非登录 shell PATH 缺失**：通过 `wsl -d Ubuntu-22.04 -- bash -s` 执行命令时，默认不包含 `~/.local/bin`，所有脚本首行统一加上 `export PATH="$HOME/.local/bin:$PATH"`。
4. **纯英文路径与 NTFS 权限**：项目已迁移至纯英文路径 `/mnt/e/users/VScodeProject/C++/UCAS-2026-Fall_Software-and-system-security/lab2a-rop`，彻底避免了中文路径兼容问题；若在 NTFS 挂载盘执行 ELF 遇到 `chmod +x` 权限限制，可将单个目标文件临时复制到 `/tmp/ex2a_run` 调试，再将日志与脚本回写到 `challenges/` 与 `evidence/`。
5. **glibc 2.35 兼容性要点**：
   - 64 位调用 `system()` 存在 `movaps` 16 字节栈对齐要求，需在 ROP 链中适当插入 `ret` gadget；
   - 32 位 `ret2libc3` 需使用本机 `/lib32/libc.so.6` 计算真实偏移；
   - `ret2shellcode` 需实测 Linux 6.6 内核对旧 ELF `GNU_STACK RWE`（`READ_IMPLIES_EXEC`）的实际内存页权限。
