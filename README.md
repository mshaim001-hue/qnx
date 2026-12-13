# QNX 8.0 Safety & RT Auditor

A host-side tool for finding real-time timing hazards in QNX-targeted C/C++.
The included motor workload is a simulation, not firmware for a physical
device. The linter and report do not certify safety or schedulability.

## Quick start: no API key, no QNX installation

Requires Python 3.11+, GNU Make, and Git for the patch check.

```sh
make test
make demo
git apply --check --directory=examples/rt-motor-controller/broken artifacts/report/controller.patch
```

Open `artifacts/report/index.html`. The reproducible source-only check finds
four diagnostics in the broken source (IPC timeout, two heap operations, mutex
priority protocol) and zero in the patched source. Those are static counts,
not measured deadlines or latencies. The demo does not change checked-in files.

```sh
PYTHONPATH=src python3 -m qnx_rt_audit scan examples/rt-motor-controller/broken --format json --out artifacts/scan.json
# Exit 1 means the scanner succeeded and found errors.
PYTHONPATH=src python3 -m qnx_rt_audit explain artifacts/scan.json
PYTHONPATH=src python3 -m qnx_rt_audit patch artifacts/scan.json --source examples/rt-motor-controller/broken
```

Use `python3 -m pip install -e .` in a virtual environment for the two CLI
entry points. Exit codes: 0 no static errors, 1 static errors, 2 tool failure.
Use `--config` with a JSON object containing `disabled_rules`, or
`// qnx-audit:ignore QNX-RT-004` on or immediately above a justified line.

## QNX 8.0 QEMU build and evidence capture

- QNX version: licensed QNX SDP 8.0 / eligible QNX Everywhere distribution.
- Target: a dedicated local QNX 8.0 QSTI guest in QEMU x86_64 with SSH enabled.
- Toolchain: `qcc -Vgcc_ntox86_64`. Use an SDK-supported host; a Linux x86_64
  host is recommended for this workflow. The Python-only tools work separately.
- Follow the [official QNX Codelabs](https://qnx.github.io/codelabs/) for getting
  the image and booting the guest. Use a verified known host key, an SSH alias,
  and separate runner credentials. The repo distributes no QNX image or SDK.

```sh
. "$HOME/qnx800/qnxsdp-env.sh"   # adjust to your licensed installation
sh scripts/setup_check.sh
export QNX_QEMU_SSH=qnx-local    # configure this alias for your verified local guest
make verify-qemu
make demo
PYTHONPATH=src python3 -m qnx_rt_audit.verify run --mode replay
```

The live script builds both variants, copies the executables only to the
specified guest, runs each with a host timeout, and records `qcc` output,
`uname -a` and measured `RTSTAT` lines. It refuses to overwrite a previous
capture. Copy only reviewed, redistributable text evidence to Git. Replay
validates file digests, variant identity and source digests before presenting
measured data. A manifest documents an operator's procedure; hashes alone do
not attest where an artifact was obtained. If there is no capture, auto mode
runs the explicitly labelled source-only demo, and explicit replay fails.

**Evidence of QNX use:** source in `examples/rt-motor-controller/{broken,fixed}`
uses Neutrino `ChannelCreate`, `ConnectAttach`, `MsgReceive`, `MsgSend` and
`MsgReply`. QNX 8.0 defaults to priority inheritance for mutex attributes; the broken
sample explicitly turns it off rather than treating the default as broken.
The fixed version uses `TimerTimeout` for SEND and REPLY and
`PTHREAD_PRIO_INHERIT` for the shared mutex. `common.mk` selects the x86_64
QNX compiler profile. These source references do not replace a real build/run.

## Optional BYOK explanation

`qnx-rt-audit explain artifacts/scan.json --mode llm --provider openai` sends
only built-in rule descriptions, not source, file paths or snippets.
OpenAI defaults to `gpt-6.3-astra`, then `QNX_RT_AUDIT_MODEL` or an explicit
`--model` takes precedence. Credentials come only from the environment.
Without a key, or on provider failure, explanations fall back to offline.
The hosted model ID and live API path are not verified here. Model prose is
advisory; the patch command uses only allowlisted offline templates and
rescans before emitting a diff. No model-produced patch is executed.

## Limits

The analyzer is conservative and shallow: it is not a compiler, does not
resolve macros, flow-sensitive IPC timeout scope, aliases or all call graphs,
and requires an `RT_LOOP` annotation for loop-local checks. QEMU timings
are not physical-device timings. There is no bundled actual runtime capture,
no kernel-trace parser yet, and no claim that QNX builds or runtime timing have
been verified in this workspace. See [Codelab](codelab/index.html).
