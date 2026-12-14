#!/bin/bash
# Run on the Docker host. Emulator container has no external networking.
set -euo pipefail
[ "$#" = 2 ] || { echo 'usage: run-guest.sh disk-file serial-log' >&2; exit 2; }
dir="$(cd "$(dirname "$1")" && pwd -P)"
disk="$(basename "$1")"
log="$2"
[ -r "$dir/$disk" ] && [ ! -e "$log" ] || exit 2
name="pulsebridge-qnx-$$"
trap 'docker stop -t 1 "$name" >/dev/null 2>&1 || true' EXIT
docker run --rm --name "$name" --network none --mount "type=bind,source=$dir,target=/guest,readonly" qnx-smoke-qemu:alpine322 \
  qemu-system-x86_64 -machine pc,accel=tcg -cpu max -smp 1 -m 512 \
  -drive "file=/guest/$disk,format=raw,if=ide,snapshot=on" -display none -serial stdio -monitor none \
  -nic user,model=virtio-net-pci,restrict=on -no-reboot >"$log" 2>&1 &
pid=$!
for ((i=0;i<100;i++)); do
  if grep -aq '^PB_BOOT_END' "$log"; then
    grep -aE '^(QNX |PB_RESULT)' "$log" | tr -d '\r'
    exit 0
  fi
  kill -0 "$pid" 2>/dev/null || break
  sleep 1
done
tail -25 "$log" >&2
exit 1
