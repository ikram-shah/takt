# takt QNX tests

Pass/fail of our own code only. No timing or performance numbers are recorded.

## Latest results

Final run 2026-12-08 (`evidence/*/test_run_dec8_final.log`); the same 104/104 on the security-policy images (`evidence/*/secpol/final/suite.txt`, every process started as its policy type). Both guests run QNX 8.0 from the same SDP in QEMU (TCG) on the M1 host. The binaries are the same sources built with
`qcc -Vgcc_ntoaarch64le` and `qcc -Vgcc_ntox86_64` (`-Wall -Wextra -Werror`, no warnings).

| suite | what it covers | **aarch64le guest** (target) | x86_64 guest |
|---|---|---|---|
| `test_core` | every state transition of the supervisor core, watchdog and budget ticks, the interlock hold, rejection paths | **43 passed, 0 failed** | 43 passed, 0 failed |
| `test_checker` | score → verdict thresholds, fail-safe on NaN or out-of-range scores, built-in checker, plugin loader, **the Goal 02 R9 checker plugin (`takt_gbm_checker`) loads** | **8 passed, 0 failed** | 8 passed, 0 failed |
| `test_trace` | SHA-256 (FIPS 180-4 vectors), trace record format, hash chain; edit, deletion, reordering and garbage detected; text after the hash rejected; append and resume | **9 passed, 0 failed** | 9 passed, 0 failed |
| `test_integration` | live takt-mgr + plc-sim + takt-bridge: read state, abilities dropped, COMMIT/DONE, CHECK → adaptive RECOVER, FAILED → HOLD_SAFE + line stop, watchdog in RUN and COMMIT, **watchdog under full priority-15 CPU load**, cycle budget, protocol errors, TCP bridge, slog2. **CHECK window cap (2,048 = 128 × 16):** accepted at the cap, rejected at cap + 1 and at 129 × 16 (state unchanged), and over TCP. **Trace:** rollback job recorded step by step; watchdog and abort outcomes; chain + published head; an unprivileged process can't append, truncate, unlink, rename or plant files. **Added 2026-12-07/08:** the read-only served copy (`/dev/takt/trace`) equals the file and refuses write-opens; control node (`/dev/takt/ctl`): operator sets thresholds and the trace records it, bad values rejected, refused during a job, refused to an unprivileged client; the whole attack set refused for an unprivileged AI | **26 passed, 0 failed** | 26 passed, 0 failed |
| host → guest bridge | `nc` from the host to 127.0.0.1:7070 (QEMU port forward) → takt-bridge → /dev/takt | **6 passed, 0 failed** | 6 passed, 0 failed |
| host Python client | `scripts/bridge_client.py --selftest`: background heartbeats keep a job alive, CHECK → COMMIT, adaptive RECOVER, stalled client → watchdog → HOLD_SAFE, BEGIN refused, operator release | **9 passed, 0 failed** | 9 passed, 0 failed |
| plugin | takt-mgr loads `libtakt_example_checker.so`; rejects a missing plugin at start | **2 passed, 0 failed** | 2 passed, 0 failed |
| priority negative control | `guest.sh prio_control`: the CPU-load test with the watchdog pulse **not** boosted (`-P 0`). Passes only if the specific expected failure is seen | **1 passed** | 1 passed |
| **total on the guest** | | **104 passed, 0 failed** | 104 passed, 0 failed |
| trace verifier (host, Python) | `scripts/test_trace_verify.py`: an independent Python implementation verifies a trace written on the aarch64 guest; detects an edited outcome, a deleted or reordered record, a truncated tail (with head) and an appended forgery | 7 passed, 0 failed | – |
| fault campaign | `takt-faults`, ≥ 10,000 injected faults per guest, oracle = plc-sim + trace (see `FAULTS.md`, results in `experiments/goal03_faults.md`) | see results | see results |

Runs: 2026-12-06, after the window-cap change (TAKT_CHECK_MAX_VALUES 2,048). Transcripts: `evidence/aarch64/test_run.log`, `evidence/x86_64/test_run.log`. The fault campaign ran on the build before the cap change (cap 1,024); see FAULTS.md. The earlier
repeatability runs (5/5) were on the previous build; the fault campaign now exercises the time-dependent paths
far more heavily.

## Transition coverage (test_core)

| from | event | to | test |
|---|---|---|---|
| IDLE | BEGIN seg 0 | RUN | `idle_begin_seg0_to_run` |
| IDLE | BEGIN seg ≠ 0 / bad args | (rejected, EINVAL) | `idle_begin_nonzero_segment_rejected`, `idle_begin_bad_args_rejected` |
| IDLE | RESULT / HB / RELEASE / tick | (rejected / no change) | `idle_result_heartbeat_release_rejected`, `idle_tick_no_change` |
| RUN | HEARTBEAT | RUN | `run_heartbeat_stays_run`, `run_heartbeats_keep_watchdog_quiet` |
| RUN | RESULT WORKED | CHECK → COMMIT | `run_result_worked_check_commit` |
| RUN | RESULT RECOVERABLE, goals hold | CHECK → RECOVER (same segment) | `run_result_recoverable_plain_rollback` |
| RUN | RESULT RECOVERABLE, earlier goal lost | CHECK → RECOVER (earliest lost segment) | `run_result_recoverable_adaptive_rollback`, `rollback_target_table` |
| RUN | RESULT FAILED | CHECK → HOLD_SAFE | `run_result_failed_hold_safe` |
| RUN | RESULT RECOVERABLE, retry used | CHECK → HOLD_SAFE | `run_result_retries_exhausted_hold_safe` |
| RUN | RESULT / HB / tick over budget | HOLD_SAFE (budget) | `run_result_over_budget_hold_safe`, `run_heartbeat_over_budget_hold_safe`, `run_tick_budget_hold_safe` |
| RUN | watchdog tick, heartbeat stale | HOLD_SAFE (watchdog) | `run_tick_watchdog_hold_safe`, `run_tick_fresh_no_change` |
| RUN | BEGIN / wrong seg / wrong job | (rejected) | `run_begin_rejected_busy`, `run_result_wrong_segment_or_job_rejected`, `run_heartbeat_wrong_job_rejected` |
| RUN | RELEASE | IDLE (abort, unclamp) | `run_release_aborts_to_idle` |
| COMMIT | BEGIN next | RUN | `commit_begin_next_to_run` |
| COMMIT | BEGIN wrong seg/job, RESULT | (rejected) | `commit_begin_wrong_segment_or_job_rejected`, `commit_result_rejected` |
| COMMIT | watchdog / budget | HOLD_SAFE | `commit_tick_watchdog_hold_safe`, `commit_begin_over_budget_hold_safe` |
| COMMIT | last segment | DONE (unclamp) | `commit_last_segment_to_done` |
| RECOVER | BEGIN target | RUN | `recover_begin_target_to_run`, `recover_full_rerun_then_commit` |
| RECOVER | BEGIN other | (rejected, EPROTO) | `recover_begin_other_segment_rejected` |
| RECOVER | watchdog / HB | HOLD_SAFE / RECOVER | `recover_tick_watchdog_hold_safe`, `recover_heartbeat_keeps_alive` |
| HOLD_SAFE | BEGIN / RESULT / HB / tick | (rejected / no change) | `hold_safe_rejects_begin_and_result`, `hold_safe_heartbeat_no_effect`, `hold_safe_tick_no_change` |
| HOLD_SAFE | RELEASE | IDLE (line start) | `hold_safe_release_to_idle`, `hold_safe_release_then_new_job` |
| DONE | BEGIN / RESULT / tick | (rejected / no change) | `done_rejects_begin_result_tick_quiet` |
| DONE | RELEASE | IDLE | `done_release_to_idle` |

The watchdog is also tested live, through the real `timer_create` + `SIGEV_PULSE` path:
`watchdog_hold_safe_when_heartbeats_stop` and `watchdog_in_commit_state` in test_integration.

`watchdog_fires_under_cpu_load` keeps every CPU busy with priority-15 loops before the job starts, sends no
heartbeats, and checks **from inside the load** (through plc-sim, not /dev/takt; see JOURNAL) that the line was
already stopped. It passes with the watchdog pulse at priority 21 (default). `prio_control` shows the same check
fails without the boost. Inside the transcript, the control's expected inner FAIL is prefixed `control>`.

## How to rerun

```bash
# 1. build (host): both arches, inside the qnx-build container
docker start qnx-build
docker exec qnx-build bash -c 'source ~/qnx800/qnxsdp-env.sh && cd ~/Desktop/ws/qnx/takt/qnx && make ARCH=aarch64le && make ARCH=x86_64'

# 2. boot a guest (host): ssh on 127.0.0.1:2222, takt-bridge on 127.0.0.1:7070
~/Desktop/ws/qnx/smoke/run-vm.sh aarch64le       # or x86_64

# 3. copy, run every suite, host-side bridge check; transcript -> runs/qnx-<arch>-<time>.log
cd ~/Desktop/ws/qnx/takt/qnx && ./scripts/run_on_vm.sh aarch64le  # or x86_64

# 4. stop the guest
~/Desktop/ws/qnx/smoke/run-vm.sh aarch64le stop
```

On the guest itself: `cd /data/home/root/takt && ./guest.sh unit | start | integration | demo | slog | plugin | stop`.
`integration` and `demo` each expect a fresh `start`.

Host-only quick check while editing (not a recorded result): `cc -Iinclude -Isrc src/takt_core.c tests/test_core.c && ./a.out`.
