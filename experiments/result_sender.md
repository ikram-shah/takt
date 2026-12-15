# Can the AI hand Takt its own verdict? (round 8a)

11 Dec 2026. Before: `2efaee9`. After: `7a9e593`. Pass/fail and counts only; no timing.

## 1. Who sends RESULT to /dev/takt (before)

RESULT (`TAKT_DCMD_RESULT`) is a verdict handed to takt-mgr from outside. **The AI's own client sends it.** Senders
in the tree at `2efaee9`:

| sender | file · function · line | who it is |
|---|---|---|
| a client's own `devctl()` | `qnx/tests/takt_client.h` `tk_result` l. 56 | the AI's client library (used by the integration test) |
| the simulated AI in the fault harness | `qnx/tests/takt_faults.c` `garbage_one` l. 316, 319 (random / forged RESULTs), the post-fault resumer l. 548 | the AI process |
| takt-bridge (`RESULT job seg verdict holds`) | `qnx/src/takt_bridge.c` `handle` l. 135; Python client `qnx/scripts/bridge_client.py` `result` l. 66–67 | the AI's network front end (runs as uid 1000) |
| plc-sim | never sends RESULT | the cell |

takt-mgr's handler: `qnx/src/takt_mgr.c` `io_devctl`, `case TAKT_DCMD_RESULT` l. 427–440 (at `2efaee9`).

The verdicts takt-mgr computes itself come from CHECK (`case TAKT_DCMD_CHECK`): the client sends the evidence
window, and takt-mgr's own checker scores it. The judge's QNX client (`tools/vectors_client.c` l. 311) and the fault
harness's AI (contract `TAKT_POST_BUILTIN`) already used CHECK.

## 2. Did takt-mgr check the sender's secpol type on RESULT? **No check.**

The only guard was the segment's contract (`takt_mgr.c` l. 433–436 at `2efaee9`):
```c
if (core.state == TAKT_RUN && r.job_id == core.job_id && r.segment == core.segment &&
    takt_post_checker(&core) != TAKT_POST_CLIENT) {
```
**The AI writes that contract itself**, in its own BEGIN (`post_checker = TAKT_POST_CLIENT`). So an AI could declare
itself the judge and send WORKED, and takt-mgr committed it. On a policy image this was the same: the AI's type
(`takt_ai_t`) could connect to the data channel, and nothing checked the type on RESULT.

## 3. The change (`7a9e593`)

- **Only the checker's own policy type may send RESULT.** New permission `takt:result`, held only by the new type
  `takt_checker_t` (`qnx/secpol/takt.secpol` l. 35, 49, 53, 58–62; same text in both `secure-<arch>.secpol`).
- takt-mgr checks it **first** in the RESULT handler, before the repeat lookup or any decision (`takt_mgr.c`
  `result_sender_allowed` l. 208–210, called l. 441). Any other sender, the AI, the bridge, the operator, root,
  gets **REFUSED: EPERM, reason `not_authorised`**, written to the record as
  `{"event":"result","verdict":…,"action":"refused","reason":"not_authorised"}` and counted (`result_refused=` in
  `cat /dev/takt`). Nothing is decided, committed or sent to the PLC. The decision order after the check is
  unchanged.
- **Fail closed, `SECPOL_PERM_STRICT`** (l. 708–710): no policy in force, a failed type switch, or a policy without
  the permission: every RESULT is refused.
- The round-5 gap for RELEASE / CONFIG: **a policy loaded but a failed type switch** now refuses them too
  (`policy_mode = 2`, l. 724; `policy_allows` l. 201–204); it used to skip the policy check. **Deviation, on
  purpose:** with **no policy at all**, RELEASE and CONFIG keep the operator-uid rule (as before), because refusing
  them would leave a plain image with no operator release. RESULT is refused there.

## 4. Tests, both architectures, with and without the policy

New integration tests (`qnx/tests/test_integration.c`):
- `result_from_non_checker_refused` (l. 978): the AI claims the client judges its step (`TAKT_POST_CLIENT`); this
  process (root on the plain image, `takt_ops_t` under the policy) and a child in the AI's type send WORKED by
  RESULT. Both are refused (EPERM); the cell stays in RUN; plc-sim counts no commit; `result_refused` rises by 2; the
  record holds 2 × `result/refused/WORKED/-1//not_authorised` and no commit.
- `result_from_checker` (l. 999): a child in the checker's type sends WORKED by RESULT. **Policy image: decided as
  before** (COMMIT, one plc-sim commit). **No policy: refused** (EPERM, no commit).

| image | suite (`run_on_vm.sh`) | AI / operator / root sends RESULT | checker type sends RESULT |
|---|---|---|---|
| aarch64le, no policy | **164 / 164 PASS**, 0 FAIL | REFUSED, no commit | REFUSED (no policy) |
| x86_64, no policy | **164 / 164 PASS**, 0 FAIL | REFUSED, no commit | REFUSED (no policy) |
| aarch64le, security policy (md5 `87f7b655…` built = booted) | **160 / 160 PASS**, 0 FAIL | REFUSED, no commit | **decided as before** (COMMIT) |
| x86_64, security policy (md5 `f4b91f28…` built = booted) | **160 / 160 PASS**, 0 FAIL | REFUSED, no commit | **decided as before** (COMMIT) |

- Before the change, same suites: 162 PASS per plain image (`2efaee9` build, 11 Dec). Plain is now 164 = 162 + the
  2 new tests; integration 45/45.
- Policy images: integration 41/41 plus 4 SKIP lines, printed with their reason. `lease_lapse_when_takt_mgr_frozen`
  and `lease_link_cut_holds_both_sides` need fault-injection powers the policy rightly denies the operator type
  (SIGSTOP on takt-mgr's uid; plc-sim's root-only LINK switch). `lease_restart_comes_up_held` and
  `held_then_killed_stays_held` need a restarter that starts the policy type. These tests date from 10 Dec and had
  never run on a policy image. Their first run there failed at SIGSTOP and left a job held, which also failed the
  bridge checks after it (run kept in `runs/secpol_8a_try1/`). They run on the plain images and in
  `experiments/takt_dies.md`.
- Regression, same oracle as the campaign: a standard protected fault batch, 4 cells × 25, on each plain guest:
  **100/100 pass on each**, every record chain verified, head matches. The forged RESULTs of the garbage trials are now
  refused and recorded, which does not disturb the record check.
- The recorded story run was redone (the earlier export showed an AI's RESULT accepted): **12/12 checks**, including
  "the AI can't hand Takt its own verdict". Record 39 entries, verified on the guest, on the host and in the wasm core
  (`judge-app/public/runs/story-dec11.json`).

### Test expectations changed (each with its reason in the code)
- 9 places used RESULT only as a convenient way to hand in a verdict. They now use `tk_verdict` (CHECK with a window
  whose built-in score gives the same verdict); the expected states are unchanged.
- `protocol_errors`: RESULT in IDLE expected EPROTO, now EPERM. A non-checker's RESULT is refused before protocol
  checks; the CHECK on the next line still covers EPROTO in IDLE.
- `trace_records_every_step_of_a_rollback_job`: the last verdict goes through CHECK, so the expected record is
  `check/done/…` (was `result/done/…`).
- `bridge_tcp_roundtrip`: the bridge's RESULT in IDLE now gives `ERR EPERM` (was EPROTO); the AI's RESULT that
  finished job 108 is now refused and the job finished by CHECK (same final reply).
- `action_id_repeat_applied_once`: the repeated verdict is sent as CHECK with the action id (same EALREADY / EEXIST
  checks).

## Commands
```sh
make -f qnx/host.mk test                                            # host: test_core 80/80, test_trace 10/10
cd qnx && make ARCH=aarch64le && make ARCH=x86_64                   # in the SDP container
scripts/run_on_vm.sh aarch64le                                      # plain guest
TAKT_SSH_CONFIG=…/config-x86 TAKT_BRIDGE_PORT=7071 scripts/run_on_vm.sh x86_64
experiments/scripts_dec11/secpol_8a.sh                              # both secure images: policy compile gate,
                                                                    # mkqnximage --secpol=secure, md5 proof, suite
ssh … "cd /data/home/root/takt && ./guest.sh faults protected 25 8101 4"   # aarch64le (8102 on x86_64)
demo/story.sh x86_64
```
Evidence: `experiments/evidence/result_sender/` (plain and secure suite logs, boot proofs, fault batches, driver log).

## The earlier fault campaign ran before this change
It ran the cap-2048 build: binaries in `runs/build_campaign100k/`, built 2026-12-06 17:09 from the sources committed
in `908065f` (committed two hours later the same day). Its AI already sent verdicts by CHECK, and RESULT appeared only
as forged garbage (`908065f:qnx/tests/takt_faults.c` l. 233, 236; verdicts via `ai_check` l. 302). This change is `7a9e593`. **The campaign was not re-run.**
