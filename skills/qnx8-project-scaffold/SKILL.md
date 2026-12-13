---
name: qnx8-project-scaffold
description: Use when preparing or checking an x86_64 QNX 8.0 C or C++ build.
---
1. Start with the [official QNX Codelabs](https://qnx.github.io/codelabs/).
2. Source the licensed SDP environment and run `sh scripts/setup_check.sh`.
3. Use `make -C examples/rt-motor-controller` and verify the qcc profile is `gcc_ntox86_64`.
4. Record the actual build result. A host compiler check is not a QNX build.
