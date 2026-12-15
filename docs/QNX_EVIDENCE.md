# How Takt uses QNX: where each feature is in the code

One row per row of the "How it uses QNX" table on the Devpost page. File and line are as of the commit that adds
this file. Pass/fail evidence only; no timing.

| QNX feature | What Takt does with it | File · function · line | Tested by |
|---|---|---|---|
| **Resource manager + `devctl()`** | `/dev/takt` is a resource manager; every decision (BEGIN, RESULT, CHECK, HEARTBEAT, RELEASE) is a `devctl()` and the decision is the reply. `/dev/takt/ctl` is a second, root-owned (0600) channel for privileged config. `/dev/takt/trace` serves a read-only copy of the record (any write-open gets `EROFS`). | `qnx/src/takt_mgr.c`: `main` sets `io_funcs.devctl = io_devctl` (l. 811) and attaches the path through `attach_path` → `secpol_resmgr_attach` (l. 659–662, called l. 819); `io_devctl` (l. 407); control channel `ctl_devctl` (l. 607), attached l. 838; record copy `trace_open` returns `EROFS` (l. 576–577), attached l. 903 | `qnx/tests/test_integration.c` (43 tests, `qnx/evidence/*/test_run_dec10.log`) |
| **Security policy** | RELEASE and CONFIG need the operator's uid **and** the `takt:release` / `takt:configure` permission on the caller's kernel-assigned type. **RESULT (a verdict from outside takt-mgr) is accepted only from the checker's own type** (`takt:result`, held by `takt_checker_t`); every other sender, the AI and root included, is refused and recorded (since 8a, `7a9e593`). | `qnx/src/takt_mgr.c`: `policy_allows` (l. 201–204: `if (policy_mode == 1) return perm && secpol_check_permission(&ctp->info, my_type, perm) == 0;`), used for RELEASE (l. 502) and CONFIG (l. 623); `result_sender_allowed` (l. 208–210: `return policy_mode == 1 && perm_result && secpol_check_permission(&ctp->info, my_type, perm_result) == 0;`), checked first in the RESULT handler (l. 441). Permissions looked up in `drop_abilities` with `SECPOL_PERM_STRICT` (l. 708–710). Policy: `qnx/secpol/takt.secpol` l. 53 (`class takt { release configure result };`), l. 58 (`allow takt_checker_t takt_mgr_run_t : takt { result };`) | `experiments/evals_final_dec8.md` l. 13–14 (0/2,400 attacks, uid 1000 and root); `experiments/result_sender.md` (RESULT sender, 4 images) |
| **Kernel timer pulse** | A `CLOCK_MONOTONIC` timer delivers a pulse to takt-mgr's own channel every tick (priority 21). A missed heartbeat, a passed segment deadline or an exhausted budget → HOLD_SAFE. Heartbeats never extend the deadline. | `qnx/src/takt_mgr.c`: `pulse_attach` (l. 846), `SIGEV_PULSE_INIT` (l. 853), `timer_create` (l. 855), `timer_settime` (l. 859), handler `watchdog_pulse` (l. 680). Rules in `qnx/src/takt_core.c`: `takt_tick` (l. 318), `over_deadline` (l. 82); `takt_heartbeat` (l. 282) only refreshes `last_hb_ms` (l. 288) | integration `watchdog_*`, `deadline_hold_safe_while_heartbeating`, `watchdog_fires_under_cpu_load` + its unboosted negative control (`guest.sh prio_control`) |
| **Separate processes** | The AI, takt-mgr, plc-sim (the cell) and takt-bridge are separate processes. The AI reaches Takt only by messages; the verdict, budget, PLC and record live in other address spaces. takt-mgr drops (and locks) every procmgr ability after set-up, or switches to its policy type. | `qnx/src/takt_mgr.c` `main` (l. 739), `drop_abilities` (l. 704; `procmgr_ability(... DENY \| LOCK ...)` l. 730); `qnx/src/plc_sim.c` `main` (l. 253) | `attack_set_refused_for_unprivileged_ai` (`test_integration.c` l. 695); tamper rows in `evals_final_dec8.md` |
| **HAM** | **Not used: HAM is not installed** on this SDP (only its documentation is). The restart is done by QNX **`slm`** (System Launch and Monitor, from the SDP) with `repair=restart`; takt-mgr comes back in HOLD_SAFE. | `qnx/scripts/guest.sh` l. 104–115 (slm component, `<SLM:repair>restart</SLM:repair>` l. 110); restart-into-HOLD: `qnx/src/takt_mgr.c` `main`, `TAKT_PLC_TAKEOVER` (l. 912) | `experiments/takt_dies.md`: 413/413 slm restarts into HOLD per arch |
| **Lease in `plc-sim`** | While a job is active takt-mgr renews a lease with plc-sim; a thread of plc-sim's own (priority 25) stops the line by itself if renewals stop (Takt killed, frozen, or cut off), and latches the stop until the operator releases it. | `qnx/src/plc_sim.c`: `lease_thread` (l. 60), created l. 289; `TAKT_PLC_LEASE` (l. 190), `TAKT_PLC_TAKEOVER` (l. 198), `TAKT_PLC_ACK` (l. 207), `TAKT_PLC_LINE_STOP` latches (l. 181). takt-mgr side: `lease_sync` (`takt_mgr.c` l. 329) | `test_integration.c` `lease_*`, `held_then_killed_stays_held`; `experiments/takt_dies.md` (784 / 786 stops by plc-sim on its own) |

## Does a missing policy fail closed?

**Before 8a (`2efaee9`): not at the policy layer.** `secpol_get_permission()` was called with flags `0`; with no
policy, or with a policy loaded but a failed type switch, the permissions were set to `NULL` and `policy_allows`
treated `NULL` as allowed (`return !perm || ...`). RESULT had **no sender check at all**.

**Since 8a (`7a9e593`):**
- All three permissions are looked up with `SECPOL_PERM_STRICT` (`takt_mgr.c` l. 708–710).
- **RESULT fails closed in every case:** only `takt_checker_t` holding `takt:result` is accepted (l. 208–210). No
  policy, a failed type switch, or a policy without the permission: every RESULT is refused (EPERM, recorded as
  `result/refused/not_authorised`).
- **A policy loaded but a failed type switch** now refuses RELEASE and CONFIG as well (`policy_mode = 2`, l. 724;
  `policy_allows` l. 201–204), where it used to skip the policy check.
- **No policy at all:** RELEASE and CONFIG keep Takt's operator-uid rule alone (l. 497, l. 618), as before. Making
  them refuse too would leave a plain image with no way to release a held cell; the negative control "no policy,
  root AI" (`evals_final_dec8.md` l. 21) shows what that mode does not protect.
