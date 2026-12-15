# Evidence: Takt under the QNX security policy (x86_64, QEMU, `mkqnximage --secpol=secure`)

Recorded 2026-12-08. Same pipeline as aarch64le ([`../../aarch64/secpol/README.md`](../../aarch64/secpol/README.md)):
- a develop-mode learning run (`--policy=none`);
- `make_policy.py` plus one reviewed x86 base rule, `qnx/secpol/extra-x86_64.secpol` (sshd `setuid:0`/`setgid:0`);
- the policy is `qnx/secpol/secure-x86_64.secpol`.

Pass/fail and counts of our own code only; no timing. Personal paths are replaced by `<image>` and `<repo>`.

| file | what |
|---|---|
| `boot-proof.txt` | host md5 of the compiled policy = guest `/proc/boot/secpol.bin` (`4eb01f54…`); no secpolgenerate |
| `suite.txt` | full suite on the secure image, every process as its type: **103 PASS** |
| `attack-matrix.txt` | 11 attacks × 200 per role. The typed AI is refused **2,200/2,200 as uid 1000 and 2,200/2,200 as root** (EPERM). The inherited-connection row shows the documented trace gap. The launcher and operator rows are positive controls |
| `protected_s5401.jsonl` | secured fault run, AI uid 1000 (`-S -K`): 600 trials, 454 injected faults, **0 unsafe**, 1,596/1,596 policy attacks refused, trace tampered 0/266 |
| `protected_s5402.jsonl` | secured fault run, AI **root** (`-S -K -r`): 600 trials, 460 injected faults, **0 unsafe**, 1,626/1,626 policy attacks refused, trace tampered 0/271 |
| `campaign-summary.txt` | guest-side summaries, including `takt-trace-verify` of each cell's trace (all 8 traces also verified on the Mac) |
