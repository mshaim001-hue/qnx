# PulseBridge: The screen stops. Does the loop?

A **synthetic** donor-heart transport timing experiment for the Robotics & Medical track. Not a medical device, a physiological model, or software for a real pump.

A transport screen can stall without the operator knowing what the control loop is doing. This experiment compares two QNX layouts: display work inline with the loop versus display work in a separate, lower-priority process. It changes both separation and scheduling so it demonstrates the layouts, not the contribution of either change in isolation.

## Watch the recorded experiment
Open [demo/index.html](demo/index.html) in a browser (download or clone first), select one of three matched runs, and click **Replay display overload**. The animation is slowed, but all event times are actual guest readings. It runs entirely offline. Only app-side timing is measured, not physical flow or safety.

| Layout | Late per run (50 scheduled updates) | Max update gap across runs |
| --- | --- | --- |
| Shared | 14, 14, 14 | 299.816 ms |
| Isolated | 0, 0, 0 | 25.027 ms |

The guest ran on QNX 8.0.0 (x86_64), one emulated virtual CPU, QEMU 10.0.0 TCG, ARM64 Docker Desktop on Apple Silicon. Each run scheduled 50 updates at 20 ms intervals and used an 8 ms lateness limit and a 300 ms display work window. These are demo inputs, **not medical thresholds**. Guest monotonic clock measurements on a software emulator are not a benchmark or a deadline guarantee for physical hardware. Serial output happens after each timed loop, not in it.

See [serial evidence](evidence/qnx8-qemu-serial.txt). It is the delimited experiment block from the guest console, with CRLF normalized and unrelated boot lines excluded. The exporter rejects inconsistent, incomplete, duplicate or synthetic-host-only logs.

## Reproduce with licensed QNX SDP 8

1. Set up QNX Software Center using [the official instructions](https://www.qnx.com/developers/articles/inst_6963_4.html). In QSC, use your own entitlement to install baseline `com.qnx.qnx800` (Linux x86-64 toolchain) to `~/qnx800`. The Mac experiment used Ubuntu 24.04 linux/amd64 inside Docker for this build step. This is an experimental host configuration, not official macOS SDK support. The prebuilt developer desktop/QSTI is not needed.
2. In that Linux environment, as the same licensed user, run `bash scripts/build-guest.sh "$PWD" "$HOME/pulsebridge-vm"`. The recipe uses `qcc`, `mkqnximage`, and the boot snippets to add a static test binary. It refuses to overwrite an existing image directory.
3. Copy the resulting **local** raw disk `~/pulsebridge-vm/output/disk-qemu` to the host without uploading or redistributing it. On the host:
   ```sh
   docker build -f scripts/Dockerfile.qemu -t qnx-smoke-qemu:alpine322 .
   bash scripts/run-guest.sh /path/to/disk-qemu new-serial.log
   ```
   The emulator container has no external networking, read-only image input, no published ports, and a disposable guest overlay. Its console provides the test evidence; SSH is neither required nor used.
4. The parser takes the delimited guest console records. Regenerate the replay with:
   ```sh
   python3 scripts/export-replay.py new-serial.log demo/template.html demo/index.html
   ```
   Use the bundled evidence file instead of `new-serial.log` to reproduce the checked-in page without a guest.

Proprietary SDK files, images, license data, and credentials are intentionally not included.
