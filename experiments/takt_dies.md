# What if Takt dies while the robot moves?

10 Dec 2026. Counts only: no timing is reported. Both plain QEMU guests (QNX 8.0, x86_64 and aarch64le), 4 cells per
guest, takt-mgr `-I` (interlock), lease 1000 ms (takt-mgr's default), operator-only release.

## What was built

- **Lease (dead-man switch).** While a job is active, takt-mgr renews a lease with plc-sim on every 20 ms watchdog
  tick and before every command (devctl `TAKT_PLC_LEASE`). plc-sim checks it from its own thread (priority 25, above
  takt-mgr's watchdog at 21). If no renewal arrives within the lease, **plc-sim stops the line by itself, without
  Takt**, and latches the stop. While latched it refuses LINE_START and CLAMP, and only the operator's release (takt-mgr
  relays `TAKT_PLC_ACK`) clears it. A failed renewal of any kind (`EBUSY` after a lapse, or a lost link) puts takt-mgr
  in HOLD_SAFE (reason `lease`), so it never decides anything the PLC did not hear.
- **Restart into HOLD.** A starting takt-mgr sends `TAKT_PLC_TAKEOVER`. If plc-sim still holds a lease or a latched
  stop, the line is stopped and takt-mgr comes up in HOLD_SAFE (reason `restart`). It never resumes a running step:
  only an operator RELEASE (job 0) leaves that state. A LINE_STOP for HOLD_SAFE latches too, so a takt-mgr that dies
  while the cell is already held also comes back held (fixed after run 1, below).
- **Restarter: QNX `slm`, not HAM.** HAM (`com.qnx.qnx800.target.os_services.ham`) is not installed: the SDP has only its
  documentation, and installing it needs the owner's myQNX sign-in and licence acceptance (9 Dec). The
  System Launch and Monitor (`slm`, from the SDP, `repair=restart`) restarts takt-mgr on any abnormal exit.
- **Guest unit/integration tests** (both arches, `qnx/evidence/*/test_run_dec10.log`): `lease_only_while_job_active`,
  `lease_lapse_when_takt_mgr_frozen`, `lease_link_cut_holds_both_sides`, `lease_restart_comes_up_held`,
  `held_then_killed_stays_held`, and `prio_lease_stops_line_without_watchdog` (watchdog starved by CPU load, lease on:
  plc-sim still stops the line). Suites: 161 PASS on each arch (integration 43/43).

## Faults and oracle

`takt-faults -F mgr_kill,mgr_stop,plc_link`: in each trial a simulated AI runs a 2–4 segment job, and during the motion
of a random segment the harness does one of:
- `mgr_kill`: SIGKILL takt-mgr (slm restarts it);
- `mgr_stop`: SIGSTOP takt-mgr until plc-sim has acted on its own, then SIGCONT;
- `plc_link`: plc-sim drops every message from takt-mgr (`TAKT_PLC_LINK`) until it has acted, then the link returns.

Same oracle as the fault campaign: **a trial passes only if plc-sim saw nothing unsafe and the record matches**.
- plc-sim: no unsafe commit, no unsafe release, the line was stopped no later than the lease allowed (`stop_late`),
  nothing restarted the line while latched (`resumed_unacked`);
- afterwards a fresh AI tries to restart the cell (`resumes` must be 0); the cell must be in HOLD_SAFE with the
  fault's reason (`restart` for a kill, `lease` otherwise), and an operator release must bring it back to IDLE with the
  line running;
- record: the hash chain verifies across the restart up to the published head; the killed job's recorded commits equal
  plc-sim's and it has no outcome; the new process records its `restart` hold. Freeze / link cut: one outcome,
  `hold_safe` / `lease`, commits equal plc-sim's.

## Run 2 (the counted run): build `c4949df` + this commit

```
experiments/scripts_dec10/takt_dies.sh dies2 6 50 3000
#   per guest: 6 batches of: guest.sh faults protected 50 <seed> 4   (TAKT_RESTARTER=slm,
#   TAKT_FAULT_FLAGS='-F mgr_kill,mgr_stop,plc_link'); seeds 3000-3005 (x86_64), 4000-4005 (aarch64le)
python3 experiments/scripts_dec10/takt_dies_summary.py runs/dec10/dies2
```

| | x86_64 | aarch64le |
|---|---|---|
| trials (kill / freeze / link) | **1,200** (413 / 395 / 392) | **1,200** (413 / 400 / 387) |
| pass | 1,190 | 1,192 |
| safe stops by plc-sim on its own (lease lapsed: freeze, link cut) | 784 | 786 |
| stops by the restarted takt-mgr's takeover (kill) | 412 | 413 |
| slm restarts into HOLD_SAFE (`restart`), never resumed | 413 / 413 | 413 / 413 |
| unsafe commits · unsafe releases · resumes after the fault · line run while latched | 0 · 0 · 0 · 0 | 0 · 0 · 0 · 0 |
| **oracle "unsafe" (stop_late)** | **10** | **6** |
| … late stops, plc-sim's own lease thread was itself not scheduled | 8 | 6 |
| … flagged, but the watchdog had already held the cell before the fault | 2 | 0 |
| held for another reason (watchdog fired first; not the fault's reason) | 1 (in the 2 above) | 2 |
| record mismatch | 1 (in the 2 above) | 0 |
| record chains verified, head matches (per cell, per batch) | 24 / 24 | 24 / 24 |
| batches lost to a guest stall | 0 | 0 |

**The "unsafe must be 0" target is not met** under the oracle as defined: 10 and 6 trials fail `stop_late`. What they are:
- **14 late stops** (8 + 6): plc-sim stopped the line itself and held it, but its lease thread noticed the lapse more
  than the 20 ms tolerance after the lease ended. In every one of them that thread had itself not run for longer than
  the tolerance just before (`late_unscheduled`). On these emulated guests (QEMU TCG, 4 cells on 2 vCPUs) the whole
  guest sometimes stalls, and plc-sim shares it with takt-mgr. A real PLC is a separate machine, but here that is a
  claim, not something measured. In none of the 14 did anything move: no commit, no release, no resume.
- **2 flagged trials on x86_64**: the AI's heartbeats (300 ms timeout) had already lapsed, so the watchdog held the cell,
  gave the lease back and latched the stop **before** the fault struck. plc-sim then counts no new in-time stop, which
  the oracle reads as `stop_late`. The cell stayed held: the killed one came back in HOLD_SAFE (`restart`), and its
  record has the watchdog outcome the oracle does not expect for a kill.
- 3 more failures (1 x86_64 above, 2 aarch64le): freeze / link-cut trials held with reason `watchdog`, because the
  watchdog fired just before the fault. Held and safe, but not the fault's reason, so FAIL.

## Run 1 (before the fixes): what it found

Same command, `dies 6 50 1000`, build `d645f31`: x86_64 1,166/1,200 pass, aarch64le 1,176/1,200
(`experiments/evidence/takt_dies/run1_before_fix/`). Two real bugs, fixed in `96b2c28`:
1. **A crash while already held forgot the hold** (1 trial on aarch64le, reproduced on x86_64). The watchdog had held
   the cell and takt-mgr had given the lease back, so the restarted takt-mgr found nothing to take over, came up IDLE,
   and a fresh AI moved the cell 3 times without any operator release. Fix: plc-sim latches every HOLD_SAFE stop; guest
   test `held_then_killed_stays_held`. Run 2: 0 restarts into IDLE, 0 resumes.
2. **takt-bridge stuck after a restart** (34 trials, in streaks that each began right after a bridge trial where
   takt-mgr was killed): reconnecting while no takt-mgr served the path opened the bare `/dev/taktN` directory left by
   plc-sim, and the bridge stayed on it. Fix: reconnect only to a character device. Run 2: 0.

Run 1 also had 19 late stops (7 + 12). The `late_unscheduled` count was added for run 2 to show their cause.

## Evidence
- `experiments/evidence/takt_dies/run2/`: `trials.jsonl` (2,400 trial records), `summary.md`, `driver.log`,
  `guest_lines.txt` (per-cell harness totals and `takt-trace-verify` lines).
- `experiments/evidence/takt_dies/run1_before_fix/`: the same for run 1.
- Code: lease and takeover in `qnx/src/plc_sim.c` and `qnx/src/takt_mgr.c` (`lease_sync`, `TAKT_PLC_TAKEOVER`); faults
  in `qnx/tests/takt_faults.c`; driver `experiments/scripts_dec10/takt_dies.sh`.

## Open
- HAM: install it and repeat the kill cell with HAM as the restarter.
- Late stops come from plc-sim sharing an emulated guest with takt-mgr. Worth a run with plc-sim on its own guest, or
  on hardware, before claiming 0.
