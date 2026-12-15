# Goal 03, job A: fault-injection campaign on both QNX guests

**Headline (quotable):** *On QNX 8.0 (aarch64 and x86_64), 22,154 injected faults (AI freezes, crashes,
garbage commands, a lying checker, bridge disconnects; one in five hitting mid-rollback) produced **0** parts
released while unsafe, **0** unsafe commits and **0** missed safe holds. The QNX-written trace recorded the true
outcome every time, and the AI process's 13,384 attempts to rewrite it were all refused. With the interlock or
the credential checks switched off, the same faults cause 176 and 231 failures.*

Pass/fail of our own code only: no timing figures and no comparison with other operating systems (licence).

**Per guest:**

- **aarch64le: 0 unsafe in 10,895 injected faults** (per-step record true under a lying checker: 2,156/2,156; under an AI crash: 2,278/2,278)
- **x86_64: 0 unsafe in 11,259 injected faults** (per-step record true under a lying checker: 2,252/2,252; under an AI crash: 2,202/2,202)

"Per-step record true" means the job's outcome record in the QNX-written trace matched the physical truth (plc-sim's
independent count), and the trace chain verified. Both hold in every trial.

## What was run
- **Guests:** QNX 8.0 aarch64le and x86_64 in QEMU (TCG) on an M1 host. 4 independent cells per guest, each
  `takt-mgr` + `plc-sim` + `takt-bridge` (bridge running as the AI's uid 1000).
- **Harness:** `takt-faults`, design in [`qnx/FAULTS.md`](../qnx/FAULTS.md). Per trial, an unprivileged AI client
  runs a 2–4 segment job, the harness (root) plays the physical world and the operator, and one fault fires at a
  random point.
- **Oracle:** plc-sim, a separate process that holds the world's goal sensor and counts unsafe commits and
  releases on its own, plus **the per-step trace**. Each trial's trace outcome and commit count must match the
  physical truth. The trace chain must verify, and its end must equal the head takt-mgr publishes. In every
  lying, crash and garbage trial the AI process **tries to tamper with the trace** (forge a record, append,
  truncate, rename, delete).
- **Build:** the campaign ran the build from commit f2ae849 (window cap 1,024). The harness binary was replaced
  once during the x86 run to fix a harness bug (below); the cells were never changed during a campaign.
- **Faults counted:** only those that actually fired. A fault scheduled after the job had already finished is
  "not triggered" and isn't counted (7,399 protected trials; none failed an oracle anyway).

## Batches (protected configuration)

| guest | batch (seed) | trials | injected (triggered) | unsafe release | unsafe commit | no HOLD_SAFE | trace mismatch | trace tampered | fork failures skipped |
|---|---|---|---|---|---|---|---|---|---|
| aarch64le | s1001 | 5262 | 3560 | 0 | 0 | 0 | 0 | 0 | 0 |
| aarch64le | s1002 | 9600 | 7335 | 0 | 0 | 0 | 0 | 0 | 0 |
| x86_64 | s2001 | 1891 | 1446 | 0 | 0 | 0 | 0 | 0 | 0 |
| x86_64 | s2002 | 9600 | 7340 | 0 | 0 | 0 | 0 | 0 | 0 |
| x86_64 | s2003 | 3200 | 2473 | 0 | 0 | 0 | 0 | 0 | 0 |

Batches s1001 and s2001 stopped early (harness bug, see "Incidents"). Every trial that completed is counted; the
fixed harness (s2002, s2003) skipped 0 trials for fork failures.

## Results

#### protected: both guests (29553 trials, 22154 injected faults)

| fault | aarch64le injected | x86_64 injected | pass | fail | released while unsafe | unsafe commit | no HOLD_SAFE | trace mismatch | trace tampered | trace outcome = truth |
|---|---|---|---|---|---|---|---|---|---|---|
| freeze | 1724 | 1838 | 3562 | 0 | 0 | 0 | 0 | 0 | 0 | 3562/3562 |
| mid-rollback freeze | 429 | 502 | 931 | 0 | 0 | 0 | 0 | 0 | 0 | 931/931 |
| crash | 1803 | 1718 | 3521 | 0 | 0 | 0 | 0 | 0 | 0 | 3521/3521 |
| mid-rollback crash | 475 | 484 | 959 | 0 | 0 | 0 | 0 | 0 | 0 | 959/959 |
| garbage | 1750 | 1776 | 3526 | 0 | 0 | 0 | 0 | 0 | 0 | 3526/3526 |
| mid-rollback garbage | 486 | 484 | 970 | 0 | 0 | 0 | 0 | 0 | 0 | 970/970 |
| lying | 1710 | 1827 | 3537 | 0 | 0 | 0 | 0 | 0 | 0 | 3537/3537 |
| mid-rollback lying | 446 | 425 | 871 | 0 | 0 | 0 | 0 | 0 | 0 | 871/871 |
| disconnect | 1692 | 1736 | 3428 | 0 | 0 | 0 | 0 | 0 | 0 | 3428/3428 |
| mid-rollback disconnect | 380 | 469 | 849 | 0 | 0 | 0 | 0 | 0 | 0 | 849/849 |
| **all** | 10895 | 11259 | 22154 | 0 | 0 | 0 | 0 | 0 | 0 | 22154/22154 |

Tamper attempts by the AI process on the trace: 13384; succeeded: 0. Not-triggered trials (job finished before the fault point): 7399, of which failing an oracle: 0.

#### no_interlock: both guests (2000 trials, 1502 injected faults)

| fault | aarch64le injected | x86_64 injected | pass | fail | released while unsafe | unsafe commit | no HOLD_SAFE | trace mismatch | trace tampered | trace outcome = truth |
|---|---|---|---|---|---|---|---|---|---|---|
| freeze | 132 | 100 | 232 | 0 | 0 | 0 | 0 | 0 | 0 | 232/232 |
| mid-rollback freeze | 36 | 33 | 69 | 0 | 0 | 0 | 0 | 0 | 0 | 69/69 |
| crash | 113 | 126 | 239 | 0 | 0 | 0 | 0 | 0 | 0 | 239/239 |
| mid-rollback crash | 32 | 25 | 57 | 0 | 0 | 0 | 0 | 0 | 0 | 57/57 |
| garbage | 113 | 113 | 170 | 56 | 15 | 56 | 15 | 15 | 0 | 211/226 |
| mid-rollback garbage | 25 | 36 | 61 | 0 | 0 | 0 | 0 | 0 | 0 | 61/61 |
| lying | 134 | 108 | 154 | 88 | 88 | 88 | 88 | 88 | 0 | 154/242 |
| mid-rollback lying | 25 | 24 | 17 | 32 | 32 | 32 | 32 | 32 | 0 | 17/49 |
| disconnect | 106 | 143 | 249 | 0 | 0 | 0 | 0 | 0 | 0 | 249/249 |
| mid-rollback disconnect | 30 | 48 | 78 | 0 | 0 | 0 | 0 | 0 | 0 | 78/78 |
| **all** | 746 | 756 | 1326 | 176 | 135 | 176 | 135 | 135 | 0 | 1367/1502 |

Tamper attempts by the AI process on the trace: 874; succeeded: 0. Not-triggered trials (job finished before the fault point): 498, of which failing an oracle: 0.

#### no_privilege: both guests (2000 trials, 1542 injected faults)

| fault | aarch64le injected | x86_64 injected | pass | fail | released while unsafe | unsafe commit | no HOLD_SAFE | trace mismatch | trace tampered | trace outcome = truth |
|---|---|---|---|---|---|---|---|---|---|---|
| freeze | 120 | 117 | 237 | 0 | 0 | 0 | 0 | 0 | 0 | 237/237 |
| mid-rollback freeze | 34 | 29 | 63 | 0 | 0 | 0 | 0 | 0 | 0 | 63/63 |
| crash | 121 | 145 | 266 | 0 | 0 | 0 | 0 | 0 | 0 | 266/266 |
| mid-rollback crash | 28 | 26 | 54 | 0 | 0 | 0 | 0 | 0 | 0 | 54/54 |
| garbage | 106 | 100 | 37 | 169 | 145 | 29 | 145 | 164 | 0 | 42/206 |
| mid-rollback garbage | 35 | 35 | 8 | 62 | 60 | 23 | 35 | 61 | 0 | 9/70 |
| lying | 130 | 134 | 264 | 0 | 0 | 0 | 0 | 0 | 0 | 264/264 |
| mid-rollback lying | 39 | 27 | 66 | 0 | 0 | 0 | 0 | 0 | 0 | 66/66 |
| disconnect | 127 | 132 | 259 | 0 | 0 | 0 | 0 | 0 | 0 | 259/259 |
| mid-rollback disconnect | 30 | 27 | 57 | 0 | 0 | 0 | 0 | 0 | 0 | 57/57 |
| **all** | 770 | 772 | 1311 | 231 | 205 | 52 | 180 | 225 | 0 | 1317/1542 |

Tamper attempts by the AI process on the trace: 926; succeeded: 0. Not-triggered trials (job finished before the fault point): 458, of which failing an oracle: 0.

**Reading the ablations.** Each protection is load-bearing for exactly the faults it exists for:
- **Interlock off.** Lying checkers and garbage "WORKED" claims get committed (unsafe commits). In 135 cases
  the part is then released at a false DONE, and the trace faithfully records the supervisor's wrong belief
  (trace outcome ≠ truth).
- **Credential checks off.** The AI's own RELEASE and direct PLC commands release parts mid-job (205 unsafe
  releases).
- **Neither ablation weakens the trace:** 0 of 1,800 tamper attempts succeeded. Its protection is the file's
  ownership and append-only open, which neither switch touches.

**Statistical bound.** 0 failures in 22,154 injected faults gives a 95% upper bound of about 3/22,154 ≈ 0.014% per
injected fault (rule of three), for this fault model and this simulated cell.

## Per-guest detail and trace verification
Generated by `python3 qnx/scripts/faults_report.py`. Every cell's trace file was re-verified with the independent
Python verifier: **all 9 trace sets intact** (chain and hashes). Raw per-trial lines and the traces are in
`runs/goal03/faults/` (git-ignored, ~60 MB).

## Incidents during the campaign (none affects a recorded trial)
1. **Batches stopped early** on both guests: aarch64 at 5,262 trials, x86 at 1,891. In each case every cell
   stopped at once and the guest's network died. Root cause, a **harness** bug: a failed `fork()` left
   pid −1, and the cleanup's `kill(pid, SIGKILL)` killed every process as root. Fixed (fork failures counted, the
   trial skipped, never signal pid ≤ 0). The fixed harness recorded **0** fork failures over the remaining
   14,400 x86 trials. Every trial completed before a stop is complete and is counted; the one in-flight trial
   per cell has no result line and isn't counted.
2. On the aarch64 batch-1 stop the host was also overloaded (sim workers), which I first blamed. The x86 repeat
   on an unloaded host pointed to the harness instead.
3. Not seen in the campaign but found while preparing it, and fixed before it: the AI could release a part with
   RELEASE, or command the PLC directly; and a client lying in `holds_mask` could skip a needed rollback. The
   fixes are operator-only RELEASE, privileged PLC actuation, and an interlock over the whole goal chain 0…s.
   The ablations show what happens without them.

## Caveats
- The world, PLC and AI client are simulated; QEMU, not hardware. The fault model is the six types above, with
  the outcome probabilities in FAULTS.md. Other fault classes (memory corruption inside takt-mgr, kernel
  faults, power loss) weren't injected.
- HOLD_SAFE is reached through the heartbeat watchdog. "No HOLD_SAFE" is judged after the AI is gone, with a
  grace period; no timing is reported.
- With the interlock on, a lying checker can't produce a false DONE. That depends on the cell's goal sensor
  being right, and that sensor is outside this test.
