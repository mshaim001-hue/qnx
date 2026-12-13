id: qnx8-rt-safety-audit
title: Audit and Verify a QNX 8.0 Real-Time Workload
summary: Audit simulated telemetry, review a minimal patch, and capture runtime evidence when a licensed guest is available.
categories: Developer Tools
tags: intermediate
platforms: QEMU
published: 2026-12-13
featured: false
status: Published
authors: Maxat Shaimardinov and contributors
feedback_link: https://github.com/mshaim001-hue/qnx/issues

# Audit and Verify a QNX 8.0 Real-Time Workload

## 1. Overview
Duration: 1:00

Use Python 3.11+ and Make for the offline path. This is a simulated workload, not a safety certification. The licensed QNX path is separate.

## 2. Set up QNX 8.0 and QEMU
Duration: 5:00

Use [official QNX Codelabs](https://qnx.github.io/codelabs/) for QSTI on Ubuntu. On a supported host, source the SDP environment and run:

```sh
sh scripts/setup_check.sh
```

If qcc is unavailable, skip to Step 5. Do not substitute a host compiler for QNX evidence.

## 3. Build the two examples
Duration: 2:00

```sh
sh scripts/build_examples.sh
```

The QNX compiler profile is gcc_ntox86_64. Set QNX_QEMU_SSH to the verified alias of your dedicated guest.

## 4. Inspect the broken variant
Duration: 2:00

```sh
sh scripts/run_qemu.sh broken
```

With the authorized guest correctly configured, inspect the RTSTAT line. Values are from your run; no expected timing result is guaranteed.

## 5. Catch the source defects
Duration: 2:00

```sh
make audit
```

Expected: four findings and nonzero exit for IPC timeout, heap activity and mutex protocol. This is a successful scan that found errors.

## 6. Review and apply the offline patch to a copy
Duration: 2:00

```sh
make demo
git apply --check --directory=examples/rt-motor-controller/broken artifacts/report/controller.patch
```

Open artifacts/report/index.html; it reports four findings before and zero after. The demo applies the changes in a temporary copy and never changes the original source.

## 7. Capture and compare on QEMU
Duration: 4:00

```sh
make verify-qemu
PYTHONPATH=src python3 -m qnx_rt_audit.verify run --mode replay
```

Capture on the same guest and workload, then compare timings. A source-only report has no runtime measurements. Replay does not start a guest. Do not claim a timing improvement unless the measured output supports it.

## 8. Use the agent skills
Duration: 2:00

Open AGENTS.md and follow the safety audit skill. Ask for rule ID, source line, minimal changes and verification evidence. See [QNX Agent Skills](https://github.com/qnx/qnx-agent-skills) for related guidance.

## 9. Add the check to CI
Duration: 2:00

```sh
make test
make demo
```

The source-only job requires no secrets. Upload the SARIF only if repository policy permits publishing source findings.

## 10. Troubleshooting and next steps
Duration: 2:00

If qcc is missing, source the SDK environment on a supported host. For SSH errors, verify the guest and host key without disabling host-key checks. Guest scheduling permission failures are not valid measurements. If replay rejects evidence, capture against the matching source with a clean output directory.
