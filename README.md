# lab2a-rop — 栈溢出与 ROP 实验（EX2A）

> 软件与系统安全（UCAS 2026 Fall）· Linux x86 / x86-64 · WSL2 Ubuntu 22.04

## 目录结构

```text
lab2a-rop/
├── challenges/        # 8 道实验题（每题含二进制、源码、脚本、README.md 与 assets/）
├── deliverables/      # 最终实验报告与提交 ZIP
└── scripts/           # 公共脚本（tool.py、export-report.py、package-submission.py、verify-env.sh）
```

## 题目索引

| 编号 | 题目 | 层次 | 目录与记录 |
| --- | --- | --- | --- |
| 01 | `ret2text` | 基础 | [challenges/01-ret2text/README.md](challenges/01-ret2text/README.md) |
| 02 | `ret2shellcode` | 基础 | [challenges/02-ret2shellcode/README.md](challenges/02-ret2shellcode/README.md) |
| 03 | `ret2syscall` (`rop`) | 基础 | [challenges/03-ret2syscall/README.md](challenges/03-ret2syscall/README.md) |
| 04 | `ret2libc1` | 基础 | [challenges/04-ret2libc1/README.md](challenges/04-ret2libc1/README.md) |
| 05 | `ret2libc2` | 基础 | [challenges/05-ret2libc2/README.md](challenges/05-ret2libc2/README.md) |
| 06 | `ret2libc3` | 基础 | [challenges/06-ret2libc3/README.md](challenges/06-ret2libc3/README.md) |
| 07 | `ret2csu` (`level5`) | 中级 | [challenges/07-ret2csu-level5/README.md](challenges/07-ret2csu-level5/README.md) |
| 08 | `SROP` (`smallest`) | 高级 | [challenges/08-srop-smallest/README.md](challenges/08-srop-smallest/README.md) |

## 常用命令

```bash
# WSL 中设置公共脚本路径（单题目录内运行脚本并保存日志到 ./assets/）
export LAB=/mnt/e/users/VScodeProject/C++/UCAS-2026-Fall_Software-and-system-security/lab2a-rop
export PYTHONPATH="$LAB/scripts:$PYTHONPATH"
python3 -u exp_*.py | tee ./assets/run_log.txt
```

```powershell
# 导出 PDF/DOCX 报告（从 deliverables/report.md）
python .\scripts\export-report.py

# 合规打包校验（正式提交时去掉 --dry-run 并指定 --video）
python .\scripts\package-submission.py --name "你的姓名" --id "你的学号" --dry-run
```
