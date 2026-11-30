# EX2A 原始课件要求核对基线表

> **核对来源**：`E:\users\桌面\软件与系统安全\实验 2 讲解 2026.pdf`（《软件与系统安全》实验 2A & 2B 讲解，刘鹏，UCAS，日期 `2026/11/26`，共 116 页，其中第 1–75 页为实验 2A，第 115 页为技术分享与报告建议）。
> **核对日期**：2026-11-30

| 核对项 | 原始课件逐字规定 | 对应页码 | 核对状态 |
| --- | --- | --- | --- |
| 课件版本与讲师 | 《软件与系统安全》实验 2A & 2B 讲解，刘鹏（UCAS），2026/11/26 | P1–P2 | 已核实 |
| 实验 2A 主题 | 2A：基于栈溢出的 ROP 利用（Linux）；深入理解 ELF/PE 结构与装入过程、虚拟内存空间、编译/链接期防护机制（RELRO/Canary/ASLR/PIE/NX） | P2, P4, P6–P12 | 已核实 |
| 基础样例 6 题 | `ret2text`、`ret2shellcode`、`ret2syscall`、`ret2libc`（由易到难共 3 题：`ret2libc1`、`ret2libc2`、`ret2libc3`）；参考 `https://ctf-wiki.org/pwn/linux/user-mode/stackoverflow/x86/basic-rop/` | P4, P17–P71 | 已核实 |
| 进阶样例 2 题 | CTF-wiki 中级 ROP 任选其一（`medium-rop/`）+ 高级 ROP 任选其一（`advanced-rop/advanced-rop/`），写出完整实验过程 | P5 | 已核实 |
| 样例源码/二进制来源 | 均取自官方公开教学题库 `github.com/ctf-wiki/ctf-challenges`（`pwn/linux/user-mode/stackoverflow/`） | P4–P5 | 已核实 |
| 目录与命名规范 | 顶层目录：`姓名_学号_EX2A`（示例：`张三_202618008829001_EX2A`，**确认前缀为「姓名」而非「学名」**）<br>1. `姓名_学号_ex2A_src`<br>2. `姓名_学号_ex2A_play.mp4`<br>3. `姓名_学号_ex2A_report.pdf` 或 `.docx` | P3 | 已核实 |
| 提交包 README 规定 | **无需 README，想说的全放在文档里即可。Git 链接必须写进去。** | P3 | 已核实 |
| 压缩格式与加密 | **只要 ZIP，不要 rar、7zip 等格式，不要加密** | P2 | 已核实 |
| 开源仓库要求 | 所有代码必须开源，GitHub / Gitee / GitLab 有完整记录；担心代码被抄袭可在提交后将 repo 设置为 public | P2–P3 | 已核实 |
| 实验报告要求 | Writeup 正文 **≥4 页**（PDF 或 DOCX）；P115 强调：先描述赛题条件、**How 比 What 重要**（对比不同解题思路）、包含 Best Practice / 方法论总结 | P5, P115 | 已核实 |
| 演示视频要求 | 文件名 `姓名_学号_ex2A_play.mp4`；课件未硬性规定时长/分辨率，建议 1080p、清晰展示环境与全部 8 题稳定 getshell | P3 | 已核实 |
| 截止时间与评分 | `2026 年 12 月 10 日 23:55` 前提交到课程网站（UTC+8 北京时间）；全班 131 人按完成情况排名打分 | P2 | 已核实 |
