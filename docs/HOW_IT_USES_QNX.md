# How Takt uses QNX

Takt supervises a learned robot policy one task segment at a time. After each segment a checker scores it, and
the supervisor decides: **COMMIT**, **RECOVER** (roll back to the earliest segment whose goal no longer holds), or
**HOLD_SAFE** (stop the line, keep the part clamped). This page explains which QNX mechanism each part relies on
and why, and links the test or log that shows it working.

**Scope.** Everything here runs on QNX 8.0 (aarch64le) in QEMU on a host. Under the QNX licence terms this page
reports **pass/fail of our own code only**: no timing or performance figures, and no comparison with other
operating systems. Evidence files are in [`qnx/evidence/aarch64/`](../qnx/evidence/aarch64/). The same suite also
passes on an x86_64 guest ([`qnx/evidence/x86_64/`](../qnx/evidence/x86_64/)).

Latest aarch64 run: **79 passed, 0 failed** ([`test_run.log`](../qnx/evidence/aarch64/test_run.log)), and the
time-dependent integration suite passed 5/5 repeats ([`integration_repeat5.log`](../qnx/evidence/aarch64/integration_repeat5.log)).

```
 policy / sim (host)                      QNX 8.0
 ──────────────────                      ──────────────────────────────────────────────────────────────
 client ──TCP 7070──▶ takt-bridge ──MsgSend(devctl)──▶ takt-mgr  (/dev/takt)   one channel, one thread
                                                         ▲   ▲        │
                         timer_create → SIGEV_PULSE ─────┘   │        ├──slog2──▶ buffer "takt"
                         (watchdog, priority 21)             │        └──MsgSend(devctl)──▶ plc-sim (/dev/takt/plc)
                         any process: cat /dev/takt ─────────┘
```

---

## 1. Resource manager: the supervisor is a file, `/dev/takt`

**What we do.** `takt-mgr` ([`qnx/src/takt_mgr.c`](../qnx/src/takt_mgr.c)) calls `resmgr_attach()` to take the
pathname `/dev/takt`. A `read()` returns the live state; `devctl()` carries the five commands (BEGIN, CHECK,
RESULT, HEARTBEAT, RELEASE). `plc-sim` takes `/dev/takt/plc` the same way.

**Why QNX.** On QNX a resource manager is an ordinary user process: the process manager routes `open()` on that
path to it. So:
- Any tool can inspect the supervisor with no client library: `cat /dev/takt` prints state, counters and the last
  transitions, as an operator, a test, or the TCP bridge would read them.
- The supervisor isn't a kernel driver. It's a separate, restartable process that the process manager isolates
  like any other, and it only receives the messages addressed to its path.
- Access control is a file mode on the path (`0666` in this demo; tighten for a real cell).
- `/dev/takt/plc` resolves to a *different* process than `/dev/takt` (the longest matching prefix wins), so
  the PLC can be swapped for a real one without changing takt-mgr.

**Evidence.** `read_idle_state`, `plc_read_text`; every `--- cat /dev/takt ---` block in
[`replay/demo_stdout.txt`](../qnx/evidence/aarch64/replay/demo_stdout.txt).

## 2. Message passing: the decision is the reply

**What we do.** Each command is a `devctl()`, which is a synchronous `MsgSend()`. The client stays blocked until
takt-mgr replies, and the reply *is* the decision: state, rollback target segment, checkpoint pose, checker
score, verdict. takt-mgr runs one dispatch thread on one channel. Commands, the watchdog pulse and `read()`s all
arrive on that channel and are handled one at a time.

**Why QNX.** Send/receive/reply is the native IPC of the microkernel, so the "ask, then wait for the verdict"
pattern a segment supervisor needs is a single call. There's no polling, no callback and no shared memory to
lock. Because every event, timer ticks included, goes through the same receive loop, the state machine in
[`takt_core.c`](../qnx/src/takt_core.c) needs no locks and sees events in a single order.

**Evidence.** `happy_path_commit_done`, `check_adaptive_rollback` (the reply carries `next=0 pose=200` after a
lost grasp), `protocol_errors` (wrong-state commands are refused with `EPROTO`/`EBUSY`/`EPERM`, and the state is
unchanged), and the 41 transition tests in `test_core`.

## 3. Priorities: the watchdog cannot be starved by busy work

**What we do.** The watchdog pulse is created with priority **21** (`takt-mgr -P`, default 21). Normal work runs
at 10. When the pulse arrives, the kernel runs takt-mgr's receiving thread at the pulse's priority for as long
as it handles it.

**Why QNX.** QNX schedules strictly by priority, and a pulse or message carries its priority to the thread that
receives it. A safety timer therefore doesn't depend on the rest of the system being idle.

**Evidence: a test with a negative control.** `watchdog_fires_under_cpu_load` keeps **every CPU busy with
priority-15 loops**, starts a job, sends no heartbeats, and checks from inside the load whether the watchdog has
already stopped the line.
- With the pulse at priority 21: **pass**. The line was stopped while the load was still running.
- Control, `guest.sh prio_control` (same test with `-P 0`, so the pulse inherits priority 10): the expected
  failure is observed. The line is **not** stopped until the load ends. The transcript shows it as `control>`
  lines in [`test_run.log`](../qnx/evidence/aarch64/test_run.log).

**Priority inheritance, found while writing that test.** The first version checked the state by *reading
`/dev/takt` from a priority-15 process*. That read boosted takt-mgr's thread to 15 (the client's priority), and
the thread finished the queued watchdog pulse before answering. So even the unboosted watchdog seemed to work.
The test now observes through plc-sim instead. Inheritance is what you
want for commands: a high-priority client is never stuck behind lower-priority work in the supervisor. It
doesn't help a watchdog, which has to act exactly when *nobody* is sending. That's why the pulse needs its own
priority.

## 4. Watchdog: a kernel timer delivering a pulse

**What we do.** `timer_create(CLOCK_MONOTONIC)` with a `SIGEV_PULSE` sigevent aimed at takt-mgr's own channel
fires every tick. The pulse handler calls `takt_tick()`, which moves the cell to **HOLD_SAFE** if a job in
RUN, COMMIT or RECOVER has missed its heartbeat deadline, or has used up its per-job cycle budget.

**Why QNX.** The timer is a kernel object, and its expiry arrives as a message on the same channel as everything
else. There's no signal handler, no extra thread and no race with the command path. Heartbeats are the
client's job: if the policy process, the host, or the network link hangs, heartbeats stop and the kernel timer
still fires. The bridge deliberately doesn't fake liveness.

**Evidence.** `watchdog_hold_safe_when_heartbeats_stop`, `watchdog_in_commit_state`, `budget_hold_safe`,
`py_stall_watchdog_hold_safe` (a stalled host-side client), scenario B in
[`replay/demo_stdout.txt`](../qnx/evidence/aarch64/replay/demo_stdout.txt) (`t32 RUN->HOLD_SAFE (watchdog, seg 0)`).

## 5. slog2: every decision is logged

**What we do.** takt-mgr registers a slog2 buffer set named `takt` and logs each transition, each checker score
with its verdict, each PLC action, refused commands, and the abilities probe. Read it with `slog2info -b takt`.

**Why QNX.** slog2 is the system logger every QNX component uses. Writes go into the process's own buffer, so
logging from inside the decision path doesn't need a log daemon to be responsive. The record can be read back
with the standard tool, and doesn't depend on anyone having watched the console.

**Evidence.** `slog2_has_transitions`. The full buffer for the replay run (from takt-mgr start through all
three scenarios) is in [`replay/demo_slog2.txt`](../qnx/evidence/aarch64/replay/demo_slog2.txt).

## 6. Least privilege: abilities dropped after start-up

**What we do.** Once takt-mgr has attached its path, created its timer and registered slog2, it calls
`procmgr_ability()` to **deny and lock every ability** for root and non-root. To check, it then tries to attach
a second pathname. That's refused (`pathspace_probe=denied`), and the result appears in `cat /dev/takt`. plc-sim
drops its abilities the same way.

**Why QNX.** QNX splits root's power into fine-grained procmgr abilities. A supervisor that has finished
setting up gives up the rest, so a bug in a command handler can't be turned into, for example, taking over
another device path, spawning processes, or changing priorities.

**Evidence.** `abilities_dropped`; the `abilities=dropped pathspace_probe=denied(Operation not permitted)` line in
every `cat /dev/takt` and in slog2. Note that the watchdog keeps working after the drop (the tests above run on
a takt-mgr with abilities dropped).

## 7. HOLD_SAFE keeps the part clamped

**What we do.** On HOLD_SAFE, takt-mgr tells the PLC to **stop the line** and leaves the fixture **clamped**. An
operator RELEASE restarts the line but **does not unclamp**; the fixture is released only when a job completes
(DONE) or an operator aborts a running job. This is a confirmed project decision (2026-12-06).

**Why QNX.** The PLC is a separate resource manager reached by `devctl()`. The safe-state action is an
ordinary synchronous message with a reply, so takt-mgr knows the line stop was accepted, and logs it to slog2.
If the PLC process isn't there, takt-mgr still enters HOLD_SAFE and counts the failure (`plc_errors`). That
path is implemented but **not yet covered by a test**.

**Evidence.** `check_failed_hold_safe_line_stop` (line stopped, `clamped == 1`), and scenario B in
[`replay/demo_stdout.txt`](../qnx/evidence/aarch64/replay/demo_stdout.txt): `fixture=clamped line=stopped line_stops=1`
after the watchdog, then `fixture=clamped line=running` after RELEASE.

## 8. Client credentials: the AI can't release the part or drive the cell directly

**What we do.** Every QNX message carries the sender's credentials, and a resource manager can read them per
message (`iofunc_client_info_ext()` → `cred.euid`):
- takt-mgr accepts **RELEASE only from the operator's uid** (default 0). The AI client runs as an unprivileged
  user, so its RELEASE gets `EPERM`, and so does any RELEASE arriving through `takt-bridge -u 1000`.
- plc-sim accepts **actuation** (clamp, unclamp, line start/stop, commit) **only from privileged
  credentials**, i.e. the supervisor. The AI can read the PLC but can't unclamp a part by talking to it directly.

**Why QNX.** Authorisation is a property of the message itself. No token or protocol field can be forged, and
it doesn't depend on the client being honest.

**Evidence.** The fault campaign sends unauthorised RELEASEs and direct PLC commands in its *garbage* faults.
The **no_privilege ablation**, with both checks switched off, shows those commands releasing parts while the
job is unfinished. Results: `experiments/goal03_faults.md`.

## 9. The eval trace is written by QNX, and the AI can't edit it

**What we do.** takt-mgr appends one hash-chained JSON record per supervisor step (verdict, action, rollback
target, outcome) to a root-owned file it opened `O_APPEND` before dropping its abilities. The current head hash
is published in `cat /dev/takt`, so a truncated tail is detectable too. With the **interlock** (`-I`), a
commit also needs the cell's own goal sensor to agree, so a lying checker can't turn into a `done` record.
See [`qnx/TRACE.md`](../qnx/TRACE.md).

**Why QNX.** The supervisor is a separate, isolated process with its own credentials, and the AI reaches it
only through messages it validates. What ends up in the record is the supervisor's decision, not the AI's
claim.

**Evidence.** `test_trace` and the 5 trace tests in `test_integration`; `scripts/test_trace_verify.py` (an
independent Python verifier on a guest-written trace). In the fault campaign, every trial's outcome record and
commit count are checked against the physical truth, and the AI process tries to tamper with the trace in
every lying, crash and garbage trial.

## 10. The checker plugs in without touching the supervisor

**What we do.** CHECK takes a feature window, runs the loaded checker (built-in or a `dlopen`ed plugin), and
maps the score to a verdict with two thresholds. NaN or out-of-range scores fail safe (HOLD_SAFE). See
[`qnx/CHECKER_API.md`](../qnx/CHECKER_API.md).

**Real-data checker result (sealed real recordings, run once; [`CLAIMS.md`](../CLAIMS.md) R1).**
On Toyota HSR handovers the checker caught **40 of 65 failed steps (62%, 49–72%)
with 1 of 24 good steps flagged**. That's not factory grade yet. On robots and labs it never saw, without their own
labels, it fails: Kinova handovers sit at chance (AUROC 0.50), and DROID is near chance (72/600 caught at 5.5% false
alarms). Trained on each cell's own labelled runs and calibrated from 50 good runs, it is proved on 3 of 4 held-out
cells (Toyota HSR 73.7/102, DROID RAIL 53.0/103 and TRI 30.1/73, all at ≤4.3% false alarms). DROID RPL is not
proved (7.0% false alarms). This learned checker runs in Python off the target and is not yet a QNX plugin. Whatever
checker is loaded, the interlock still refuses a commit that the cell's goal sensor contradicts (replay scenario "Lying checker").

---

## Not done yet (honest gaps)
- No real hardware: QEMU (TCG) only, a simulated PLC, and a simulated policy client.
- Priorities: only the watchdog pulse has an explicit priority. Adaptive partitioning (CPU budgets for the
  policy versus the supervisor) isn't used yet.
- No automatic restart of takt-mgr (e.g. by a high-availability manager); a crashed supervisor currently
  needs an operator.
- The PLC-absent path (`plc_errors`) isn't tested.
- The checker plugin runs inside takt-mgr's single dispatch thread. While a model is scoring, nothing else
  is handled, **including the watchdog pulse**, so a slow model delays HOLD_SAFE. Before the real model goes
  in, either it's small enough or scoring moves to its own lower-priority thread.
