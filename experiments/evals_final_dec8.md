# Takt QNX evals — final results, 2026-12-08

Every QNX-side eval, run to completion on QNX 8.0 in QEMU (aarch64le and x86_64).
Pass/fail and counts of our own code only: no QNX timing or performance figures and no comparison with any other OS.
All results below are from the **final build** (trace writer thread, read-only served copy of the record, policy v5),
except the 100k campaign, which ran the cap-2048 build from 2026-12-07 (checksum-verified on every guest).

| eval | aarch64le | x86_64 | evidence |
|---|---|---|---|
| **Full test suite, plain image** (original guests) | **104 passed, 0 failed** | **104 passed, 0 failed** | `qnx/evidence/<arch>/test_run_dec8_final.log` |
| **Full test suite, security-policy image** (secure mode; every Takt process runs as its policy type) | **104/104** | **104/104** | `qnx/evidence/<arch>/secpol/final/suite.txt` |
| policy the kernel runs = policy built (md5) | `e1a0b038…` = `e1a0b038…` | `521e0117…` = `521e0117…` | `…/secpol/final/boot-proof.txt` |
| **Tamper test, 12 attacks × 200**, AI as uid 1000, type `takt_ai_t` | **0 / 2,400 succeeded** (all EPERM) | **0 / 2,400** | `…/secpol/final/attack-matrix.txt` |
| same, AI as **root**, type `takt_ai_t` | **0 / 2,400** | **0 / 2,400** | same |
| same, root AI holding an *inherited* filesystem connection | 801 / 2,400 (the trace-file and directory attacks only) | 801 / 2,400 | same |
| → but the record the evaluation reads (served read-only copy) | file truncated to 0 records; served copy **400 records, chain ok, head matches** | same | `#` lines at the end of `attack-matrix.txt` |
| positive controls: operator / root login shell | operator configures, releases, drives the PLC; launcher only its own allowed actions | same | same |
| **Secured fault run, AI uid 1000** (`takt-faults -S -K`, 4×150) | 600/600 pass, 471 injected, **0 unsafe**, 1,698/1,698 policy attacks refused, trace tampered 0/283 | 600/600, 471 injected, **0 unsafe**, 1,758/1,758 refused, 0/293 | `…/secpol/final/protected_s5561.jsonl`, `…s5661` |
| **Secured fault run, AI root** (`-S -K -r`, 4×150) | 600/600, 469 injected, **0 unsafe**, 1,716/1,716 refused, 0/286 | 600/600, 452 injected, **0 unsafe**, 1,746/1,746 refused, 0/291 | `…s5562`, `…s5662` |
| traces of those runs, re-verified on the host | intact (8/8) | | `trace_verify.py` |
| negative control, **no policy**: root AI | — | 10 of 11 attacks get through; root-AI fault batch 197/200 fail, 86 unsafe | `qnx/evidence/x86_64/nopolicy/` |
| **Frozen disk** (trace on `takt-sink`, whose writes never return): final build | 3/3 jobs pass (commit, watchdog HOLD_SAFE, rollback) | 3/3 | `experiments/evidence/frozen_disk/` |
| negative control: the old synchronous-trace takt-mgr | **3/3 HUNG** (the supervisor waited for the disk) | **3/3 HUNG** | same |
| **fault campaign** (both guests) | superseded: see the later campaign | | `experiments/fault_campaign_rule12.md` |
| → total | the later campaign: **0 unsafe in 150,244 injected faults** (CLAIMS Q1) | | |
| **Freeze capture** (stall cause) | captured twice (s7102, s7105) | captured once (s7003) | `experiments/evidence/stall_study/` |
| → cause | the guest's block-filesystem driver (`devb-virtio` / `devb-eide`) deadlocks on a mutex chain; everything touching the disk blocks; QEMU, its network and Takt's own processes are fine. The trace-writer thread (verified by the frozen-disk test above) keeps the decision path and the watchdog independent of the disk | | |
| codelab from a clean folder | every Must hold matched | every Must hold matched | `docs/codelab.md` "Run report" |

## Fixes these evals forced (all re-verified above)
- **Trace verifiers accepted text after the hash.** Found by the fuzzer; fixed in C, Python and the replay page.
- **Root signals root.** Fixed: takt-mgr and plc-sim switch to their own uids.
- **Inherited connections bypass `channel_connect`.** The harness AI now starts clean. The record the evaluation
  reads is the read-only served copy.
- **Policy-join bug.** A two-item `gain_priv` line wasn't stripped, which broke the x86 compile; fixed.
- **`iofunc/chown`:** needed by takt-mgr to give its record to its own uid. Even then, ownership and abilities did
  **not** stop the inherited-connection root AI. That negative result is recorded in `qnx/SECPOL.md`.
- **Synchronous trace writes under the supervisor's lock.** Exposed by the stall study; replaced by a writer thread.
  The frozen-disk test proves the difference.
- **Harness/test infrastructure:**
  - `mkqnximage` needs `LC_ALL=C` for policy images;
  - QEMU's vmdk descriptor grows on every open until the disk disappears; `run-vm.sh` now rewrites it;
  - the first supervisor deleted stalled batches' traces;
  - stale guests answering on a reused port (now stopped first, and caught by the md5 check).

## Not covered
- No real hardware: QEMU (TCG) guests only, a simulated PLC and a simulated AI client.
- A root AI with an inherited filesystem connection can still destroy the trace **file** (durability). It cannot alter
  the served copy, and the difference is detected.
- The deadlock inside the guest's `devb` driver is diagnosed, not fixed (it's not our code). Takt is now built so that
  it doesn't matter to the decision path.
