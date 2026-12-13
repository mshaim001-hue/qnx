#!/bin/sh
set -eu
: "${QNX_QEMU_SSH:?set the SSH alias for your already booted local QNX 8.0 QEMU guest}"
case "$QNX_QEMU_SSH" in ''|-*|*[!a-zA-Z0-9_.@-]*) echo 'Invalid SSH alias' >&2; exit 2;; esac
out=${1:-recorded/rt-motor-controller}
test ! -e "$out/manifest.json" || { echo "Refusing to overwrite an existing capture" >&2; exit 2; }
mkdir -p "$(dirname "$out")"
tmp=$(mktemp -d "$(dirname "$out")/.qnx-capture.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
sh scripts/setup_check.sh >/dev/null
for variant in broken fixed; do
  mkdir -p "$tmp/$variant"
  make -B -C examples/rt-motor-controller "$variant" >"$tmp/$variant/build.log" 2>&1 || { cat "$tmp/$variant/build.log" >&2; exit 1; }
  ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=8 "$QNX_QEMU_SSH" 'uname -a' >"$tmp/$variant/target.txt"
  sh scripts/run_qemu.sh "$variant" >"$tmp/$variant/stdout.txt"
done
python3 - "$tmp" "$out" <<'PY'
import datetime, json, shutil, subprocess, sys
from pathlib import Path
from qnx_rt_audit.verify import VARIANTS, replay, sha
stage,out=map(Path,sys.argv[1:])
example=Path('examples/rt-motor-controller')
paths=[f'{v}/{n}' for v in VARIANTS for n in ('stdout.txt','build.log','target.txt')]
m={'provenance':'qnx-qemu','captured_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
   'qemu_version':subprocess.check_output(['qemu-system-x86_64','--version'],text=True).splitlines()[0],
   'source_sha256':{v:sha(example/v/'controller.c') for v in VARIANTS},
   'sha256':{p:sha(stage/p) for p in paths}}
(stage/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
replay(stage,example)
for name in (*VARIANTS,'manifest.json'):
    if (out/name).exists():
        raise SystemExit(f'Capture path already exists: {out/name}')
out.mkdir(parents=True,exist_ok=True)
for name in (*VARIANTS,'manifest.json'):
    shutil.move(stage/name,out/name)
PY
