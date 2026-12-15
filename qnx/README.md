# takt / qnx — the supervisor on QNX 8.0

After every task segment a learned robot policy runs, the **checker** scores it and **takt-mgr** decides:
commit, recover (adaptive rollback to the earliest segment whose goal no longer holds), or hold safe.

```
 Host (policy, sim)                        QNX 8.0 guest
 ─────────────────                         ────────────────────────────────────────────────────────────
 takt client ──TCP 7070──▶ takt-bridge ──devctl──▶ /dev/takt  (takt-mgr)
   BEGIN / HB / CHECK / RESULT / RELEASE                │  state machine  RUN → CHECK → COMMIT | RECOVER | HOLD_SAFE
                                                        │  watchdog       timer_create + SIGEV_PULSE (prio 21) → HOLD_SAFE
                                                        │  checker        built-in or plugin .so (CHECKER_API.md)
                                                        │  slog2          buffer "takt"
                                                        └──devctl──▶ /dev/takt/plc  (plc-sim: clamp, line stop)
```

| path | what |
|---|---|
| `include/takt_proto.h` | devctl codes and payloads for /dev/takt and /dev/takt/plc |
| `include/takt_checker.h`, `src/takt_checker.c` | checker interface, built-in checker, plugin loader |
| `src/takt_core.[ch]` | state machine, no OS calls (unit-tested) |
| `src/takt_mgr.c` | /dev/takt resource manager |
| `src/plc_sim.c` | /dev/takt/plc |
| `src/takt_bridge.c` | TCP 7070 ↔ devctl |
| `checkers/example_checker.c` | plugin template |
| `tests/` | `test_core`, `test_checker`, `test_integration`, `takt-demo` |
| `scripts/guest.sh`, `scripts/run_on_vm.sh` | run on the guest / drive it from the host |
| `scripts/bridge_client.py` | host-side Python client for takt-bridge (heartbeat thread, check/begin/release) |
| `TESTS.md` | results and how to rerun |
| `CHECKER_API.md` | how the checker model plugs in |
| `BLOCKED.md` | what needs Ikram (nothing right now) |
| `evidence/` | per arch (`aarch64/`, `x86_64/`): boot log, test transcript, state trace, slog2 excerpt |

`cat /dev/takt` on the guest:
```
state=HOLD_SAFE reason=watchdog job=2 segment=0/3 next=0 last_good=-1
...
t20 IDLE->RUN (begin, seg 0)
t21 RUN->HOLD_SAFE (watchdog, seg 0)
checker=goal_fraction thresholds=0.80/0.20 checks=6 last_score_milli=1000
abilities=dropped pathspace_probe=denied(Operation not permitted) plc_errors=0
```

Build and run: see TESTS.md. Nothing from ~/qnx800, no licence files and no keys are in this repo; `build/` is
git-ignored.
