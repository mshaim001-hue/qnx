#!/bin/sh
set -eu
: "${QNX_HOST:?source the licensed QNX SDP 8.0 environment first}"
: "${QNX_TARGET:?source the licensed QNX SDP 8.0 environment first}"
command -v qcc >/dev/null
qcc -V
command -v qemu-system-x86_64 >/dev/null
qemu-system-x86_64 --version
