# Draft submission — Developer Tooling & Host Tools

QNX RT Auditor helps embedded developers find timing hazards that a compiler
accepts: unbounded IPC waits, allocation in periodic paths and shared mutexes
with priority inheritance explicitly disabled. Review a deterministic explanation,
apply a minimal diff to a copy, and re-audit. A separate QNX 8.0 QEMU capture
workflow makes timing evidence inspectable without distributing an SDK.

Evidence pointers: review the broken and fixed C11 examples; compare the
Neutrino message-passing calls and the fixed TimerTimeout modes, qcc profile
in common.mk and capture checks in verify.py. Attach only genuine licensed
QNX 8.0 build/runtime evidence. Until then this is a draft, not a submission.

Before submitting: verify the qcc build and QEMU run, publish the licensed
source repo after owner's approval, record a public English YouTube video
under three minutes, and add the owner-approved Codelab URL separately.
