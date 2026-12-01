# EX2A 8 道样例证据索引与状态总表

> **最后更新**：2026-11-30  
> **环境基线**：WSL2 Ubuntu 22.04 (`Linux 6.6.87.2-microsoft-standard-WSL2 x86_64`)，glibc `2.35`，ASLR = `2`  
> **状态说明**：「基线/原理核验」表示目标二进制下载、`file`/`SHA256`/`checksec`/`readelf` 实测、源码级缺陷与防护分析已完成；「学生实测记录」表示由学生在本地隔离环境按课件独立复现后的真实脚本、日志与截图（未完成前诚实标注 `待学生独立复现`，绝不虚构）。

| 编号 | 分类 | 样例名称 | 独立目录 | 目标文件 | 实测 SHA256 | 架构 / 保护项摘要 | 基线与原理核验 | 学生实测记录 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EX2A-01 | 基础 ROP | `ret2text` | `challenges/basic/01-ret2text/` | `ret2text` + `ret2text.c` | `edf54bc12bb24c98527541034f447569b432e49433f386ec066b9c8b9435e2c5` | i386 / dynamic / Partial RELRO / No Canary / NX / No PIE | ✅ 已核验 (`evidence/01-ret2text/checksec.txt`, `notes.md`) | ⏳ 待学生独立复现 |
| EX2A-02 | 基础 ROP | `ret2shellcode` | `challenges/basic/02-ret2shellcode/` | `ret2shellcode` + `ret2shellcode.c` | `ef0b9645c0c5609d88865f831bf2deeb3ab96348ef48fe369f14c8725b17152d` | i386 / dynamic / Partial RELRO / No Canary / `GNU_STACK RWE` (RWX) / No PIE | ✅ 已核验 (`evidence/02-ret2shellcode/checksec.txt`, `notes.md`) | ⏳ 待学生独立复现 |
| EX2A-03 | 基础 ROP | `ret2syscall` | `challenges/basic/03-ret2syscall/` | `rop` + `rop.c` | `d0886c2165237b999c74266dae44eeb1e206c7f4deeb25687b20e95b830d86fe` | i386 / static / Partial RELRO / No Canary / NX / No PIE | ✅ 已核验 (`evidence/03-ret2syscall/checksec.txt`, `notes.md`) | ⏳ 待学生独立复现 |
| EX2A-04 | 基础 ROP | `ret2libc1` | `challenges/basic/04-ret2libc1/` | `ret2libc1` + `ret2libc1.c` | `c5603c89e49279a685d515b16721a7a219e8c4b99884aa6ae1a7899619389344` | i386 / dynamic / Partial RELRO / No Canary / NX / No PIE | ✅ 已核验 (`evidence/04-ret2libc1/checksec.txt`, `notes.md`) | ⏳ 待学生独立复现 |
| EX2A-05 | 基础 ROP | `ret2libc2` | `challenges/basic/05-ret2libc2/` | `ret2libc2` + `ret2libc.c` | `dbad0d8698945060f287b6ffc685c6bb9802a6da04064e22af94771fad08b238` | i386 / dynamic / Partial RELRO / No Canary / NX / No PIE | ✅ 已核验 (`evidence/05-ret2libc2/checksec.txt`, `notes.md`) | ⏳ 待学生独立复现 |
| EX2A-06 | 基础 ROP | `ret2libc3` | `challenges/basic/06-ret2libc3/` | `ret2libc3` + `ret2libcGOT.c` | `f3683777aae2eb2851f94abd00ebfb9def8eadaeac93fbafb06cbeb274003814` | i386 / dynamic / Partial RELRO / No Canary / NX / No PIE | ✅ 已核验 (`evidence/06-ret2libc3/checksec.txt`, `notes.md`) | ⏳ 待学生独立复现 |
| EX2A-07 | 中级 ROP | `ret2csu` (`level5`) | `challenges/medium/07-ret2csu-level5/` | `level5` + `level5.c` | `16c4c3a872b2cf50dfead622fee7f2087fe5472882a8179dc67eda7b7c2e7ab6` | amd64 / dynamic / Partial RELRO / No Canary / NX / No PIE | ✅ 已核验 (`evidence/07-ret2csu-level5/checksec.txt`, `notes.md`) | ⏳ 待学生独立复现 |
| EX2A-08 | 高级 ROP | `SROP` (`smallest`) | `challenges/advanced/08-srop-smallest/` | `smallest` (408 B 静态汇编 ELF) | `a8d58b7f5d884af50ea57c4e2f9b7b61d54493bf7a7a4984a45b99621c618e68` | amd64 / static / No RELRO / No Canary / NX / No PIE | ✅ 已核验 (`evidence/08-srop-smallest/checksec.txt`, `notes.md`) | ⏳ 待学生独立复现 |

## 证据归档约定（供学生补充实测记录时遵循）

1. 每道题的实测输出日志统一保存于对应目录的 `evidence/` 下（例如 `evidence/run_log.txt`、`evidence/screenshot_01.png`）。
2. 每完成一题实测并自行复核后，更新本表「学生实测记录」列与对应 `notes.md` 第 6 节，以及 Notion 任务库状态。
3. 报告中引用的所有截图、地址、运行日志必须与本表登记的证据文件一一对应，保证输入→输出完全可追溯。
