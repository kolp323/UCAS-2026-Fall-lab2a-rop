#!/usr/bin/env python3
"""Shared local process helper for course lab exercises."""

import os
import sys
from pwn import context, process

context.log_level = "info"


def start(binary_name: str):
    """Launch a local executable in the current working directory."""
    path = binary_name if os.path.sep in binary_name else f"./{binary_name}"
    return process(path)


def finish(io, cmd: bytes | None = None):
    """Handle interactive TTY sessions or collect output when piped to tee."""
    if cmd is not None:
        io.sendline(cmd)
        print(io.recvall(timeout=2).decode("utf-8", errors="replace"), end="")
        io.close()
        return

    if sys.stdout.isatty():
        io.interactive()
    else:
        io.sendline(b"id; echo DONE; exit")
        print(io.recvall(timeout=2).decode("utf-8", errors="replace"), end="")
        io.close()
