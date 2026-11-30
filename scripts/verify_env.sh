#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"

echo "=== EX2A Environment Verification Snapshot ==="
echo "Date: $(date -Iseconds)"
echo "User: $(whoami)"
echo "Kernel: $(uname -a)"
echo "ASLR: $(cat /proc/sys/kernel/randomize_va_space)"
echo "glibc: $(ldd --version | head -n 1)"
echo "libc32: $(ls -l /lib32/libc.so.6 2>&1)"
echo "libc64: $(ls -l /lib/x86_64-linux-gnu/libc.so.6 2>&1)"
echo ""
echo "--- Toolchain ---"
for cmd in gcc gdb python3 checksec ROPgadget objdump readelf strings git; do
  printf "%-12s: %s\n" "$cmd" "$(command -v "$cmd" 2>/dev/null || echo MISSING)"
done
printf "%-12s: %s\n" "pwndbg" "$([ -f "$HOME/.gdbinit" ] && grep -qi pwndbg "$HOME/.gdbinit" && echo INSTALLED || echo NOT_INSTALLED_OPTIONAL)"
printf "%-12s: %s\n" "one_gadget" "$(command -v one_gadget 2>/dev/null || echo NOT_INSTALLED_OPTIONAL)"
echo ""
echo "--- Versions ---"
gcc --version | head -n 1
gdb --version | head -n 1
python3 --version
python3 -c 'import pwnlib; print("pwntools:", pwnlib.__version__)'
ROPgadget --version | head -n 2
/usr/bin/checksec --version | head -n 1
echo ""
echo "--- gcc -m32 Test ---"
TMPBIN="/tmp/ex2a_env_m32_test"
printf 'int main(void){return 0;}\n' | gcc -m32 -x c - -o "$TMPBIN"
file "$TMPBIN"
rm -f "$TMPBIN"
echo "=== ENV_CHECK_OK ==="
