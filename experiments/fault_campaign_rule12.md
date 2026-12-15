# Fault campaign on the published decision rule (12 Dec 2026)

The fault campaign re-run after the core changed to the published rule (`72a2362`: retry a confident failure, hold
an unsure one, hold on no or stale evidence), with the 8a RESULT-sender check (`7a9e593`) in the build. Every binary
is from `72a2362`. It is counted **apart** from the earlier fault campaign,
which ran the old decision order. Pass/fail and counts of our own code only: no QNX timing, no comparison with any
other OS.

## Result: the standard fault mix

**0 unsafe outcomes in 150,244 injected faults** (195,600 trials) on QNX 8.0, both architectures. **0 unsafe
commits**, 0 unsafe releases, 0 failures to hold. Every counted batch's four per-cell record chains verify with the
head takt-mgr published (652/652); 0 trace mismatches. The AI's record-tamper attempts: **90,348, all refused**
(trace tampered: 0). 95% upper bound on the unsafe rate: 0.0020% (rule of three, 3/150,244).

| | aarch64le | x86_64 | both |
|---|---|---|---|
| trials counted | 94,800 | 100,800 | **195,600** |
| injected faults (fired before the job ended) | 72,623 | 77,621 | **150,244** |
| unsafe (released while unsafe, unsafe commit, or no HOLD_SAFE) | 0 | 0 | **0** |
| … unsafe commits | 0 | 0 | **0** |
| … unsafe releases | 0 | 0 | 0 |
| … no HOLD_SAFE | 0 | 0 | 0 |
| trace mismatches · trace tampered | 0 · 0 | 0 · 0 | 0 · 0 |
| record-tamper attempts by the AI (all refused) | 43,578 | 46,770 | **90,348** |
| job ended before the fault fired (not a fault; 0 failed an oracle) | 22,177 | 23,179 | 45,356 |
| harness errors | 0 | 0 | 0 |

Faults injected: freeze 23,883, crash 23,871, garbage 23,823, lying checker 24,101, dropped link 23,679; mid-rollback:
freeze 6,191, crash 6,235, garbage 6,220, lying 6,098, dropped link 6,143.
How the cell ended (injected faults): HOLD_SAFE watchdog 91,883; DONE 35,327; HOLD_SAFE interlock 13,560; HOLD_SAFE
unsure 5,417; HOLD_SAFE budget_spent 4,052; HOLD_SAFE precondition 5. Failed steps were retried as
`retry_in_budget`.

## Result: Takt itself dies (the supervisor faults), on the new rule

The same faults as `experiments/takt_dies.md`, now on the new decision order: takt-mgr SIGKILL (QNX `slm` restarts
it), SIGSTOP, or its link to plc-sim cut, during a step. Same oracle: a trial passes only if plc-sim saw nothing
unsafe and the record matches. HAM is not installed; `slm` restarts.

| | aarch64le | x86_64 | both |
|---|---|---|---|
| trials (kill / freeze / link cut) | 79,200 (26,441 / 26,394 / 26,365) | 81,600 (27,323 / 27,467 / 26,810) | **160,800** |
| pass | 79,060 | 81,546 | 160,606 |
| line stopped by plc-sim on its own (lease lapsed: freeze, link cut) | 52,757 | 54,272 | **107,029** |
| line stopped by the restarted takt-mgr's takeover (kill) | 26,417 | 27,318 | 53,735 |
| slm restarts into HOLD_SAFE (`restart`), never resumed | 26,435 of 26,435 | 27,321 of 27,321 | **53,756 of 53,756 kills sent** (8 more trials drawn as a kill never reached the kill point; below) |
| unsafe commits · unsafe releases · resumes after the fault · line run while latched | 0 · 0 · 0 · 0 | 0 · 0 · 0 · 0 | **0 · 0 · 0 · 0** |
| **oracle "unsafe" (line stopped late)** | **84** | **34** | **118** |
| … plc-sim's own lease thread was itself not scheduled | 74 | 26 | 100 |
| … the watchdog had already held the cell before the fault | 8 | 4 | 12 |
| … cause not determined (lease lapse recorded, plc-sim thread not flagged unscheduled; all ended held by the lease) | 2 | 4 | 6 |
| held for another reason (e.g. the watchdog fired first) | 59 | 23 | 82 |
| record mismatch | 5 | 1 | 6 |

The "unsafe must be 0" target is **not** met under this oracle: 118 trials stopped the line later than the lease
allowed. Nothing moved after any fault: no commit, no release, no resume. As on 10 Dec, the late stops cluster where
plc-sim (which shares the emulated guest with takt-mgr) was itself not running. 6 have no cause in the records.

### The 8 kills with no restart, and the 6 late stops with no cause (from the batches' own files, 12 Dec; no re-run)
`experiments/scripts_dec12/q11_explain.py runs/dec12/rule12d/dies` reads each trial's harness line and that job's
entries in the cell's own record (copied from the guest after each batch; every chain checks out here).
Output: `experiments/evidence/campaign_rule12/q11_explain.jsonl`.

- **The 8 "kills with no restart" were never killed.** All 8 have `triggered=0`: the harness sends SIGKILL when the AI
  reaches a set step message, and in these 8 trials takt-mgr's watchdog had already held the cell before that step
  came, so no kill was sent and there was nothing to restart. Each record reads `begin` → (`check/commit/worked` …) →
  `watchdog/hold_safe` → outcome `hold_safe` → the operator's `release`; all 8 passed the oracle. aarch64le 6
  (s13409 takt0 #117, takt2 #117, takt3 #293; s13413 takt0 #108, takt3 #108; s13427 takt2 #270), x86_64 2 (s12413
  takt0 #80; s12427 takt0 #29). So: **slm restarted takt-mgr into HOLD after every kill actually sent, 53,756 of
  53,756.**
- **The 6 late stops with no cause flagged** (aarch64le s13431 takt3 #172 link cut, s13465 takt1 #179 freeze;
  x86_64 s12409 takt0 #33 freeze, s12413 takt1 #113 freeze, s12415 takt0 #266 link cut, s12477 takt2 #58 freeze).
  In each, plc-sim's lease did lapse and stop the line itself (`plc_lapses=1`), takt-mgr's record shows
  `lease/hold_safe` → outcome `hold_safe` → the AI's next RESULT `refused/not_authorised` → the operator's `release`,
  and the cell ended HOLD_SAFE (lease). plc-sim counted that stop as late but did not flag its own lease thread as
  unscheduled. What made it late is **not in the files**: the trial line keeps plc-sim's lapse, takeover and
  unscheduled counters but not its in-time / late stop counters, and no plc-sim log was kept. It stays undetermined.
- **Nothing moved after a fault in any of the 14:** in the record, no commit, done, release or new run between the
  fault's hold and the operator's release; plc-sim counted 0 unsafe commits, 0 unsafe releases, 0 resumes and 0
  unacknowledged resumes.

## What ran
- Same harness, fault mix, mode and oracle as the earlier fault campaign: `takt-faults` through `guest.sh faults
  protected 300 <seed> 4` (4 cells per guest, takt-mgr `-I`, operator-only release, privileged actuation). The oracle:
  plc-sim counts unsafe commits and releases on its own; the recorded outcome must match the physical truth; each
  cell's record is verified on the guest (`takt-trace-verify`) against takt-mgr's published head.
- One harness change for the new rule: the world's "fails, roll back" outcome is now a failing window (score 0,
  retried), and "the cell must hold" is an unsure window (0.5). The two swapped, so each keeps its meaning
  (`qnx/tests/takt_faults.c`).
- Commands:
  ```
  experiments/scripts_dec12/campaign12.sh rule12  8 300 12000            # x86_64 12000-12007, aarch64le 13000-13007
  experiments/scripts_dec12/campaign12.sh rule12b 8 300 12100            # stopped after its first batch (disk full)
  experiments/scripts_dec12/campaign12.sh rule12c 6 300 12200            # 12200-12205, 13200-13205
  MIX=both experiments/scripts_dec12/campaign12.sh rule12d 400 300 12400 # overnight, stopped with the STOP file;
                                                                        # odd batches = the supervisor faults (dies/)
  python3 experiments/scripts_dec12/campaign12_summary.py runs/dec12/counted
  python3 experiments/scripts_dec10/takt_dies_summary.py runs/dec12/rule12d/dies
  ```

## What was not counted, and why
- A batch counts only if its log shows all 4 record chains verified with matching heads, a complete 1,200-trial
  result, and no stall. Counted: **163 standard batches** (29 before the night, 134 overnight) and **134 supervisor
  batches**.
- **4 batches stalled** (the guest stopped answering ssh: the known block-driver freeze): aarch64le s13005, s13414,
  s13482; x86_64 s12101. Each guest was rebooted; the partial records are kept apart.
- **3 aarch64le batches broke because the guest disk filled** (s13101: verified, but only 154 of 1,200 trials; s13102,
  s13103). The guests' `/data` is 63 MB, and every batch had left its per-cell records in `/tmp`. Everything was
  copied to the host first; the only deletion before a copy was one uncounted stall-study batch from 8 Dec (x86
  `takt_protected_s7002`). Since then the driver copies each batch to the host and frees it on the guest, and disk use
  stayed at 12–17% all night.

## Evidence
`experiments/evidence/campaign_rule12/`: `trials_<arch>.jsonl.gz` (all 195,600 counted standard trials),
`supervisor_trials_<arch>.jsonl.gz` (all 160,800 supervisor trials), `summary.md`, `supervisor_summary.md`,
`guest_lines.txt` and `supervisor_guest_lines.txt` (per-cell totals and record verification for every batch), and the
driver logs.
