# Architecture and evidence
The host parser masks comments and strings without shifting line numbers, then
applies independent rule IDs. Findings are deterministic and carry a
confidence label, rationale and remediation. The patch engine edits only
recognized source layouts, rescans before emitting unified diffs, and rejects
new severity errors. No provider response is executed or applied.

The isolated QNX guest is used only when explicitly selected. The verifier
associates checked source digests with each recorded variant and publishes
strictly parsed measured output. Static scans, recorded sessions, and live
capture are different evidence levels. Missing runtime evidence yields no
metrics. Never use this tool as the sole safety, timing or release gate.
