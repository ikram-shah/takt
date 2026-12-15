# Blocked

Nothing is blocked right now.

## Resolved 2026-12-06: aarch64le QEMU guest
Needed `startup-qemu-virt` (`com.qnx.qnx800.target.qemuvirt`) and `devb-virtio`
(`com.qnx.qnx800.target.driver.virtio.devb`). Ikram installed both with `qsc-add-packages.sh` (Ikram's sign-in).
The image then built and booted, and every takt test passes on it (TESTS.md). While it was blocked, x86_64 was
used as a stand-in.
