#!/bin/bash
# Run as non-root in a licensed Linux x86-64 QNX SDP 8 build environment.
set -eo pipefail
[ "$#" = 2 ] || { echo 'usage: build-guest.sh source-dir new-output-dir' >&2; exit 2; }
src="$(cd "$1" && pwd -P)"
out="$2"
[ ! -e "$out" ] || { echo 'Use a new image directory; refusing overwrite.' >&2; exit 2; }
. "${QNX_SDP:-$HOME/qnx800}/qnxsdp-env.sh" >/dev/null
mkdir -p "$out/local/snippets"
cd "$out"
qcc -Vgcc_ntox86_64 -static -Wall -Wextra -Werror -O2 "$src/src/pulsebridge.c" -o "$PWD/pulsebridge"
printf '[perms=0755] pulsebridge=%s/pulsebridge\n' "$PWD" > local/snippets/data_files.custom
cat > local/snippets/post_start.custom <<'BOOT'
echo PB_BOOT_BEGIN
uname -srm
for pb_i in 1 2 3 4 5 6 7 8 9 10; do
  /data/pulsebridge shared "$pb_i" || exit 1
  /data/pulsebridge isolated "$pb_i" || exit 1
done
/data/pulsebridge kill 1 || exit 1
echo PB_BOOT_END
BOOT
mkqnximage --type=qemu --arch=x86_64 --graphics=no --ssh-ident=none --build
test -s output/disk-qemu
