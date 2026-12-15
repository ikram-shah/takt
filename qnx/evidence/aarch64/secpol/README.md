# Evidence: Takt under the QNX security policy (aarch64le, QEMU, `mkqnximage --secpol=secure`)

Recorded 2026-12-07. Pass/fail and counts of our own code only; no timing. How it was built: [`../../../SECPOL.md`](../../../SECPOL.md).
Two personal paths were replaced by `<image>` and `<repo>`; nothing else was edited.

| file | what |
|---|---|
| `v2-boot-proof.txt` | md5 of the compiled policy on the host = `md5sum /proc/boot/secpol.bin` on the guest; no `/dev/secpolgenerate` |
| `v2-suite.txt` | the full suite on the secure image, every process started as its type (`TAKT_SECPOL=1`): 103 PASS |
| `v2-attack-matrix.txt` | `attack_matrix.sh 200`: 11 attacks x 200 tries per role, one JSON line per (role, attack) |
| `v2-process-ids.txt` | takt-mgr runs as uid 610, plc-sim as uid 611 after set-up; the root shell cannot even inspect them |
| `protected_s5201.jsonl`, `protected_s5202.jsonl` | secured fault campaigns (`takt-faults -S -K`, AI uid 1000; `-S -K -r`, AI root), 600 trials each |
| `v2-campaign-summary.txt` | their guest-side summaries, including `takt-trace-verify` of every cell's trace |
| `v1-attack-matrix.txt` | the same matrix on policy v1 (before takt-mgr/plc-sim left uid 0): a root AI could still signal takt-mgr |
| `v1-protected_s5102_inherited_connection.jsonl` | the v1 root-AI campaign whose AI inherited the harness's open files on `/data` (see SECPOL.md "Inherited connections") |
