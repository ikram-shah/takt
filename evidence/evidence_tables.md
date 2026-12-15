# Evidence tables

One row per claim: what was run, the count, and the file that holds it. Counts only, no timing. Real-data results
are in `REAL_DATA.md` next to this file.

## Takt dies while the robot moves (10 Dec 2026)

| claim | what was run | x86_64 | aarch64le | result | evidence |
|---|---|---|---|---|---|
| **Lease:** if takt-mgr freezes (SIGSTOP) or its link to plc-sim is cut mid-motion, plc-sim stops the line on its own, without Takt, and nothing moves until the operator releases | `takt_dies.sh dies2 6 50 3000`: freeze + link-cut trials, 4 cells per guest, build `c4949df` + `plc-sim` diagnostics | 787 trials · 784 stopped by plc-sim's lease · 0 unsafe commits / releases / resumes · 9 oracle FAIL (8 late stops, plc-sim itself not scheduled; 1 watchdog held the cell first) | 787 trials · 786 stopped by plc-sim's lease · 0 unsafe commits / releases / resumes · 8 oracle FAIL (6 late stops, plc-sim itself not scheduled; 2 watchdog held first) | **FAIL against "unsafe = 0"** (late stops count as unsafe under the oracle); no motion after any fault | `experiments/takt_dies.md`, `experiments/evidence/takt_dies/run2/` |
| **Restart into HOLD:** takt-mgr killed (SIGKILL) mid-motion is restarted (QNX `slm`; **HAM not installed**) and comes up in HOLD_SAFE, never resuming the running step | same run, kill trials | 413 trials · 413 restarts into HOLD_SAFE (`restart`) · 0 resumes · 1 oracle FAIL (watchdog had held the cell before the kill: record outcome) | 413 trials · 413 restarts into HOLD_SAFE · 0 resumes · 0 FAIL | **PASS** on aarch64le; 1 FAIL on x86_64 (cell held throughout) | as above |
| Guest tests for both | `run_on_vm.sh <arch>` | 161 PASS (integration 43/43, incl. 5 lease / restart tests) | 161 PASS | PASS | `qnx/evidence/*/test_run_dec10.log` |
| Before the fixes (run 1, `d645f31`) | `takt_dies.sh dies 6 50 1000` | 1,166/1,200 | 1,176/1,200 (1 restart came up IDLE and an AI moved: fixed in `96b2c28`) | FAIL, two bugs found and fixed | `experiments/evidence/takt_dies/run1_before_fix/` |
