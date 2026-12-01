# lab2a-rop — 栈溢出 ROP 机理分析与二进制防护实验

软件与系统安全实验 2A（UCAS 2026 Fall）· Linux x86 / x86-64 · WSL2 Ubuntu 22.04

> **说明**：本目录为实验 2A 的开发、复现与证据归档仓库；最终提交给课程网站的未加密 ZIP 包由 `scripts/package-submission.py` 按课件 P3 规范自动生成（提交包内自动排除本 `README.md` 与 `.git`）。

## 目录结构与作用

| 目录 | 作用 | 开发时放什么 |
| --- | --- | --- |
| `challenges/` | **开发主目录**（8 道实验题，分 `basic/`、`medium/`、`advanced/`） | 每题的二进制、原始 C 源码、`notes.md` 及你后续编写的验证脚本 |
| `evidence/` | **实测证据库**（集中归档，不再散落各题） | WSL 环境快照 `env-snapshot.txt`、各题 `checksec.txt`、运行日志、截图与总索引 `index.md` |
| `docs/` | **课程规范与过程文档** | 课件基线 `course-baseline.md`、环境清单 `environment.md`、视频分镜 `video-storyboard.md`、提交检查清单 `submission-checklist.md` |
| `deliverables/` | **最终交付物** | 报告源稿 `report.md`、导出的 PDF/DOCX、录制的演示视频与最终提交 ZIP |
| `scripts/` | **自动化工具脚本** | `verify-env.sh`（环境复核）、`export-report.py`（导出 PDF/DOCX）、`package-submission.py`（合规打包与校验） |

## 8 道实验题总览

| 编号 | 层次 | 题目 | 开发目录 | 证据目录 |
| --- | --- | --- | --- | --- |
| EX2A-01 | 基础 | `ret2text` | `challenges/basic/01-ret2text/` | `evidence/01-ret2text/` |
| EX2A-02 | 基础 | `ret2shellcode` | `challenges/basic/02-ret2shellcode/` | `evidence/02-ret2shellcode/` |
| EX2A-03 | 基础 | `ret2syscall` (`rop`) | `challenges/basic/03-ret2syscall/` | `evidence/03-ret2syscall/` |
| EX2A-04 | 基础 | `ret2libc1` | `challenges/basic/04-ret2libc1/` | `evidence/04-ret2libc1/` |
| EX2A-05 | 基础 | `ret2libc2` | `challenges/basic/05-ret2libc2/` | `evidence/05-ret2libc2/` |
| EX2A-06 | 基础 | `ret2libc3` | `challenges/basic/06-ret2libc3/` | `evidence/06-ret2libc3/` |
| EX2A-07 | 中级 | `ret2csu` (`level5`) | `challenges/medium/07-ret2csu-level5/` | `evidence/07-ret2csu-level5/` |
| EX2A-08 | 高级 | `SROP` (`smallest`) | `challenges/advanced/08-srop-smallest/` | `evidence/08-srop-smallest/` |

## 常用命令

```powershell
# 1. 在 WSL Ubuntu 22.04 复核实验环境（纯英文路径，无编码问题）
wsl -d Ubuntu-22.04 -- bash /mnt/e/users/VScodeProject/C++/UCAS-2026-Fall_Software-and-system-security/lab2a-rop/scripts/verify-env.sh

# 2. 从 deliverables/report.md 导出 PDF + DOCX 并校验页数 >= 4
python .\scripts\export-report.py

# 3. 演练 EX2A 合规打包与未加密 ZIP 校验（正式提交时去掉 --dry-run 并填入 --video）
python .\scripts\package-submission.py --name "你的姓名" --id "你的学号" --dry-run
```
