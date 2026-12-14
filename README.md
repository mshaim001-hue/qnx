# PulseBridge: The screen stops. Does the loop?

A **synthetic** donor-heart transport timing experiment for Robotics & Medical. No medical device, physiological model, or physical pump is involved.

## Latest result

**Emulator timing, not a medical device.** PulseBridge uses QNX to compare a synthetic periodic loop with display work inline versus in a separate, lower-priority process. It also measures how long a supervised display takes to come back after termination.

In the latest QNX 8/QEMU run, across ten matched pairs of 50 updates, the shared loop had **14–15 late updates** per run versus **0** in the isolated layout. The greatest observed update gaps were **299.570 ms** and **24.989 ms**, respectively. In the separate display-fault trial, the replacement reported ready after **245.393 ms**. There was one late update after recovery and none during display downtime. These are observations from an emulator, not guaranteed behavior or measures of physical flow.

## Watch or record

**Offline:** Open [demo/index.html](demo/index.html). The default view compares a matched pair from the final recording. Use **Play sequence** or the **Display killed** and **Measurements** controls. Timeline animation follows measured guest timestamps at 1×.

**Live on Mac:** with the new guest disk from the build steps below, run:
```sh
python3 scripts/capture.py /path/to/disk-qemu
```
It opens a loopback-only browser view: guest serial on the left and the three scenes on the right (shared, isolated, display killed). The run starts when the browser connects. QNX buffers the measurements during each one-second trial and emits them after it, so serial output doesn't perturb the timed loop; the browser then animates those measured timestamps. The browser's **Measurements** tab shows the checked-in baseline, not aggregate statistics from an in-progress capture. Full-screen the browser for a 16:9 recording. Press Ctrl-C to close the local capture server.

## First measurement set (baseline)

| Scenario | Late updates (per 50) | Longest measured gap, min–max |
| --- | --- | --- |
| Shared loop, 10 runs | 14 every time | 295.334–300.431 ms |
| Isolated loop, 10 runs | 0 every time | 23.924–24.917 ms |
| Display killed, 1 run | 0 | 23.613 ms |

On the third scene a supervisor forcibly terminates **its own synthetic display process**, verifies death by SIGKILL, then starts and confirms readiness of a replacement. Kill was initiated at +201.287 ms; replacement ready at +450.761 ms (249.474 ms, including a configured 240 ms restart backoff). The synthetic controller continues during this interval. Display readiness means the replacement toy process sent a ready signal, not that hardware or a real UI recovered.

All measurements are from [the actual guest console](evidence/qnx8-qemu-serial.txt). QNX 8.0.0 (x86_64), one virtual CPU under QEMU TCG on Apple Silicon Docker Desktop. Each run has 50 callbacks at 20 ms intervals, 8 ms lateness threshold, and a configured 300 ms overload window where applicable. These are demo settings, not clinical thresholds or hardware guarantees. The layouts differ in both priority and process separation, so this experiment does not isolate the contribution of either change.

## Earlier video rehearsal

The [rehearsal take](evidence/qnx8-qemu-video-capture.txt) is a separate QNX/QEMU capture. It had **15–21/50 late updates** (shared) versus **4–8/50** (isolated) across ten pairs. The first pair in that rehearsal had 18 and 8 late updates, with maximum gaps of 299.491 and 29.596 ms. The display replacement took 247.139 ms to signal ready; the loop completed all 50 callbacks, with four late (one during display downtime). The different run-to-run outcomes are why the emulator results are not a guarantee of real-time performance.

Render the rehearsal measurement set with `python3 scripts/export-replay.py evidence/qnx8-qemu-video-capture.txt demo/template.html /tmp/pulsebridge-video.html`. The default browser replay uses the separate final capture below.

## Final video: recorded after the experiment

The [final ten-pair capture](evidence/qnx8-qemu-final-capture.txt) used the same QNX guest and QEMU settings. Browser frame recording and video encoding started only after QEMU finished. The existing Chrome, Safari, Cursor, ChatGPT and Docker processes were left running; macOS reported about 62% CPU idle immediately before and 61% immediately after (point samples, not continuous measurements). No FFmpeg or Playwright process was detected at the start. This is not an isolated laboratory host.

- Shared layout: 14–15 late updates per 50, longest gap across runs 299.570 ms.
- Isolated layout: no late updates across ten runs, longest gap across runs 24.989 ms.
- Display fault: 245.393 ms from SIGKILL to replacement ready. One of 50 updates was late, after the display had recovered; none were late while it was down.

The screen recording is a replay of this genuine console capture. It is not a live QNX run. Reproduce the underlying playback with `python3 scripts/export-replay.py evidence/qnx8-qemu-final-capture.txt demo/template.html /tmp/pulsebridge-final.html`.

## Reproduce with licensed QNX SDP 8

1. Use your own entitlement and [QNX Software Center](https://www.qnx.com/developers/articles/inst_6963_4.html) to install baseline `com.qnx.qnx800` to `~/qnx800` in a licensed Linux x86-64 environment. We used Ubuntu 24.04 linux/amd64 inside Docker on the Mac, an experimental host configuration. QSTI isn't needed.
2. Run `bash scripts/build-guest.sh "$PWD" "$HOME/pulsebridge-vm"` there; use an unused output directory. The recipe compiles the test binary and generates the guest disk.
3. Copy the local `output/disk-qemu` to the host; don't redistribute it. On that host use:
   ```sh
   docker build -f scripts/Dockerfile.qemu -t qnx-smoke-qemu:alpine322 .
   bash scripts/run-guest.sh /path/to/disk-qemu new-serial.log
   python3 scripts/export-replay.py new-serial.log demo/template.html demo/index.html
   ```
   The emulator has no external networking, no published ports, read-only image input, and a disposable overlay. The exporter requires all 10 matched pairs, the supervised fault scene, and consistent guest measurements.
4. For recording, use the same disk with `scripts/capture.py`. No SDK, disk, credential, or license values belong in Git.

## License

MIT. See [LICENSE](LICENSE). QNX SDP, binaries, and guest images are not included or covered by this license.
