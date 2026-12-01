# EX2A 演示视频分镜脚本与录制检查清单（`姓名_学号_ex2A_play.mp4`）

> **对应要求**：原始课件第 3 页（文件名 `姓名_学号_ex2A_play.mp4`）、Notion 任务「录制演示视频 ex2A_play.mp4」。  
> **录制原则**：全程使用真实本地 WSL 终端操作，沿贯穿样例顺序清晰呈现，绝不伪造输出；录屏前隐藏个人敏感信息、环境变量与账户凭据。

## 1. 录制规格建议

- **分辨率与帧率**：`1920x1080`（1080p），30 fps，MP4（H.264 + AAC）
- **终端字号**：WSL Terminal 字号调大至 `14pt–16pt`，高对比度配色，保证视频压缩后文字与地址清晰可读
- **建议总时长**：`4–7 分钟`（节奏紧凑、重点突出，每题均展示「环境/保护状态 → 核心思路说明 → 运行结果验证」）
- **推荐录制工具**：Windows OBS Studio 或内置 Xbox Game Bar / 剪映（仅录终端与课件/代码窗口，避免录到桌面通知和隐私内容）

## 2. 逐镜头分镜表

| 镜头 | 建议时长 | 画面内容 | 讲解 / 字幕要点 | 需检查的证据对应 |
| --- | --- | --- | --- | --- |
| **S01 开场与环境核验** | 0:30 | 展示封面页（课程、实验 2A、姓名/学号）→ 切入 WSL Ubuntu 22.04 终端运行 `scripts/verify-env.sh` | 说明 WSL2 Ubuntu 22.04、Kernel 6.6、glibc 2.35、ASLR=2 及核心工具链均就绪 | `evidence/env-snapshot.txt` |
| **S02 基础 1：`ret2text`** | 0:30 | 展示 `checksec` 输出 + `ret2text.c` 关键行 → 运行学生自写验证脚本并执行 `id`/`uname -a` | 点明 `gets()` 无界溢出、No Canary/No PIE 与 NX 下代码段复用原理 | `challenges/basic/01-ret2text/` |
| **S03 基础 2：`ret2shellcode`** | 0:35 | 展示 `checksec` 与 `readelf -l`（`GNU_STACK RWE`）→ 运行验证脚本并说明 Linux 6.6 新内核权限观察 | 强调 W^X 原则、NX 防护价值及新内核对 `READ_IMPLIES_EXEC` 的收紧 | `challenges/basic/02-ret2shellcode/` |
| **S04 基础 3：`ret2syscall`** | 0:35 | 展示 `rop` 静态链接体积与 `checksec` → 运行验证脚本 | 说明开启 NX 且无 `system()` 时如何经由系统调用接口实现控制流复用及 Seccomp/CET 防御 | `challenges/basic/03-ret2syscall/` |
| **S05 基础 4：`ret2libc1`** | 0:30 | 展示 `ret2libc1.c` 与 `checksec` → 运行验证脚本 | 说明 IA-32 cdecl 栈帧传参布局与 No PIE 下 PLT 入口机制 | `challenges/basic/04-ret2libc1/` |
| **S06 基础 5：`ret2libc2`** | 0:40 | 展示 `ret2libc.c` → 分别演示方案 A（显式清栈）与方案 B（返回地址直连）运行效果 | 对比两种 IA-32 栈平衡设计的优劣（呼应课件「How > What」） | `challenges/basic/05-ret2libc2/` |
| **S07 基础 6：`ret2libc3`** | 0:45 | 展示 `ret2libcGOT.c` → 展示两阶段运行时 `libc` 基址泄漏输出与本机 glibc 2.35 计算验证 | 讲解 PLT/GOT 延迟绑定、ASLR 页内偏移不变性与 Full RELRO 防护边界 | `challenges/basic/06-ret2libc3/` |
| **S08 中级：`ret2csu` (`level5`)** | 0:45 | 展示 `level5.c`（64 位 `read` 越界 + `#undef _FORTIFY_SOURCE`）→ 演示运行结果并口述 glibc 2.35 移除 `__libc_csu_init` 演进 | 对比 32 位栈传参与 64 位寄存器传参，强调工具链演进与 16 字节栈对齐 | `challenges/medium/07-ret2csu-level5/` |
| **S09 高级：`SROP` (`smallest`)** | 0:45 | 展示 408 字节极简 `smallest` 属性 → 演示 ASLR 下运行结果 | 阐明无常规 gadget 时 `rt_sigreturn` 信号帧恢复机理及内核/硬件缓解策略 | `challenges/advanced/08-srop-smallest/` |
| **S10 总结与合规收尾** | 0:25 | 切回报告目录与 Git 仓库提交记录概览 | 总结四层纵深防御 Best Practice 与交付物一致性 | `deliverables/` + Git 仓库 |

## 3. 录前脱敏与录后质量检查清单

- [ ] 录制前已关闭微信/QQ/浏览器弹窗，终端提示符与环境变量未暴露任何 API Token、密码或非公开路径。
- [ ] 文件命名为 `姓名_学号_ex2A_play.mp4`（大小写与后缀与课件第 3 页逐字一致）。
- [ ] 使用播放器拖动检查片头、片中、片尾，确保全段音画同步、文字清晰、无花屏卡顿。
- [ ] 可选命令行自检（若本机有 `ffprobe`）：
  ```powershell
  ffprobe -v error -show_entries format=duration,size -show_entries stream=codec_name,width,height -of default=noprint_wrappers=1 "姓名_学号_ex2A_play.mp4"
  ```
