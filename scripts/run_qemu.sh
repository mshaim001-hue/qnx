#!/bin/sh
set -eu
: "${QNX_QEMU_SSH:?set the SSH alias for your already booted local QNX 8.0 QEMU guest}"
case "$QNX_QEMU_SSH" in ''|-*|*[!a-zA-Z0-9_.@-]*) echo 'Invalid SSH alias' >&2; exit 2;; esac
case "${1:-}" in broken|fixed) variant=$1;; *) echo "use broken or fixed" >&2; exit 2;; esac
dest="/tmp/qnx-rt-audit-${variant}-$$"
scp -O -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=8 "artifacts/qnx-build/$variant" "$QNX_QEMU_SSH:$dest"
# Deadline on the host; do not point this at an embedded device in service.
python3 - "$QNX_QEMU_SSH" "$dest" <<'PY'
import subprocess, sys
opts=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8',sys.argv[1]]
try:
    subprocess.run(opts+[sys.argv[2]],check=True,timeout=30)
finally:
    subprocess.run(opts+['rm -f '+sys.argv[2]],check=False,timeout=10)
PY
