---
name: qnx8-safety-rt-audit
description: Use for defensive review of priority, timing, memory and IPC behavior in QNX-targeted source.
---
1. Run `make test` and `make demo`, and inspect the finding, line and limitation.
2. Review the diff; do not auto-apply it to production. Keep priority inheritance, timeout return checks and bounded buffers visible.
3. A clean static result does not prove deadline compliance. Re-verify on the intended QNX guest and compare like-for-like workloads.
4. Use [QNX Agent Skills](https://github.com/qnx/qnx-agent-skills) as a complement, not as measured evidence.
