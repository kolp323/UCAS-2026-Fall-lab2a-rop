# 软件与系统安全 — 实验 2A：基于栈溢出的 ROP 利用（Linux）

> **说明**：本目录为内部研发、复现与证据归档工作区；最终提交给课程网站的 ZIP 包由 `scripts/build_submission_zip.py` 按原始课件第 3 页规范重新组装（提交包内不含本 `README.md`）。

## 1. 课程来源与提交规范

- **课程**：《软件与系统安全》（中国科学院大学 UCAS，实验 2A & 2B 讲解，刘鹏，2026/11/26）
- **原始课件**：`../实验 2 讲解 2026.pdf`（第 1–75 页为实验 2A）
- **截止时间**：`2026-12-10 23:55`（北京时间 UTC+8）
- **提交规范**：仅未加密 ZIP，顶层文件夹 `姓名_学号_EX2A`，内含：
  1. `姓名_学号_ex2A_src/`
  2. `姓名_学号_ex2A_play.mp4`
  3. `姓名_学号_ex2A_report.pdf`（或 `.docx`，正文 ≥4 页，内含开源仓库链接）

## 2. 实验环境摘要

- **环境**：WSL2 Ubuntu 22.04 LTS (`Linux 6.6.87.2-microsoft-standard-WSL2 x86_64`)，ASLR = `2`
- **核心工具**：`gcc 11.4.0`（支持 `-m32`）、`gdb 12.1`、`Python 3.10.12`、`pwntools 4.15.1`、`ROPgadget v7.7`、`checksec v2.4.0`、glibc `2.35`（32/64 位）
- **可选增强工具**：`pwndbg`、`one_gadget`（未安装，非本实验必需，详见 `docs/environment_inventory.md`）

## 3. 8 道样例总览

| 编号 | 分类 | 题目名称 | 目录 | 来源 |
| --- | --- | --- | --- | --- |
| EX2A-01 | 基础 ROP | `ret2text` (`bamboofox-ret2text`) | `src/basic/01_ret2text/` | CTF-wiki `basic-rop` |
| EX2A-02 | 基础 ROP | `ret2shellcode` | `src/basic/02_ret2shellcode/` | CTF-wiki `basic-rop` |
| EX2A-03 | 基础 ROP | `ret2syscall` (`bamboofox-ret2syscall/rop`) | `src/basic/03_ret2syscall/` | CTF-wiki `basic-rop` |
| EX2A-04 | 基础 ROP | `ret2libc1` | `src/basic/04_ret2libc1/` | CTF-wiki `basic-rop` |
| EX2A-05 | 基础 ROP | `ret2libc2`（双方案） | `src/basic/05_ret2libc2/` | CTF-wiki `basic-rop` |
| EX2A-06 | 基础 ROP | `ret2libc3` | `src/basic/06_ret2libc3/` | CTF-wiki `basic-rop` |
| EX2A-07 | 中级 ROP | `ret2csu` (`level5`) | `src/medium/07_ret2csu_level5/` | CTF-wiki `medium-rop` |
| EX2A-08 | 高级 ROP | `SROP` (`smallest`) | `src/advanced/08_srop_smallest/` | CTF-wiki `advanced-rop` |

## 4. 目录与文档索引

- `docs/course_requirements_baseline.md` — 原始课件要求逐字核对基线表
- `docs/environment_inventory.md` — WSL Ubuntu 22.04 环境与工具核验清单
- `docs/evidence_index.md` — 8 道样例 SHA256、防护项、运行日志与验收索引
- `docs/submission_checklist.md` — 最终提交前逐项检查清单
- `scripts/verify_env.sh` — 环境一键复核脚本
- `scripts/verify_all_pwn.sh` — 8 道样例自动化 getshell 回归验证脚本
- `scripts/build_submission_zip.py` — 按课件规范生成并校验未加密提交 ZIP
- `report/` — 实验报告 Markdown 源稿与导出 PDF/DOCX
- `video/` — 演示视频分镜稿与终端自动演示脚本
