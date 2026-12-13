#!/bin/sh
set -eu
sh scripts/setup_check.sh
make -C examples/rt-motor-controller
