---
name: qnx8-qemu-boot-debug
description: Use to boot an isolated QNX 8.0 guest and collect authorized runtime evidence.
---
1. Follow the [official QNX Everywhere QSTI setup Codelab](https://qnx.github.io/codelabs/).
2. Confirm target identity locally with `uname -a`; configure a verified SSH alias.
3. Use `QNX_QEMU_SSH=qnx-local make verify-qemu` only with the licensed toolchain and a dedicated test guest.
4. If permission or identity checks fail, stop. Keep SDKs, images and guest credentials out of Git.
5. For review, show the capture manifest and exact source commit. Never label a host or source-only result as QNX.
