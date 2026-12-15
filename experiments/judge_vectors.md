# Judge scenarios against Takt's real decision code (11 Dec 2026)

Pass/fail only. No timing is measured or reported.

## What ran
- **Browser core:** `judge-app/public/core/takt_core.wasm`, sha256 `7b11cba8fb66938285781b0e66d405e2b3bb6d35b0992f674b8fe79ef9ae64d1`.
  It is built by `wasm/build.sh` from commit 64ed129 (`BUILD.json`). Its sources are `qnx/src/takt_core.c`,
  `qnx/src/takt_checker.c` and `qnx/checkers/score_checker.c`, unchanged, plus `wasm/wasm_api.c`, which only
  translates arguments.
- **Link check:** the same sources built natively and driven with the same steps give identical reply, reason,
  retries_left and state on all 30 steps. A clean `git archive` of 64ed129 rebuilds the same sha256.
- **Command:**
  `node ~/Downloads/win-dec11/judge-app/tests/run-vectors.mjs judge-app/public/core/takt_core.wasm judge-app/public/vectors/scenarios.json`.
  Output: `runs/wasm_vectors_dec11.txt`.
- **Config change:** `evidence_max_age_ms` 300 → 250 (takt-mgr's `TAKT_SENSOR_MAX_AGE_MS`). That is the only value
  changed. The core refuses any other value rather than ignore it. `retry_budget`, `takt_ms` and `hb_timeout_ms` are
  not takt-mgr start-up settings, because every BEGIN carries them, so they stay as given. Thresholds 0.8 / 0.2 are
  takt-mgr's default.

## Result: 1/9 scenarios match (hung-policy). 16 steps differ. No expectation was edited.

### A. The reply matches; only the reason name differs (the expectation uses names Takt's enum doesn't have)
`takt_wasm_reason_text` returns the real `takt_reason_t` names, as asked.

| scenario | expected | Takt | which is wrong |
|---|---|---|---|
| clean | COMMIT/verified | COMMIT/worked | name only: expectation |
| out-of-time | HOLD/deadline | HOLD/budget | expectation. takt_ms is both the job budget and the segment deadline here; the core checks the budget first. Both are real limits. |
| stale-sensor | HOLD/stale_evidence | HOLD/stale_sensor | name only: expectation |
| duplicate-id | DUPLICATE/duplicate_action | DUPLICATE/worked | expectation. A repeat gets the first reply back, so its reason is the first reply's reason. |
| ai-release (RESULT with no evidence) | HOLD/no_evidence | HOLD/unrecoverable | expectation. No evidence scores 0, which is a FAILED verdict. |
| ai-release (AI release) | REFUSED/not_authorised | REFUSED/unrecoverable | expectation. A refusal changes nothing, so the reason stays the cell's. |
| ai-release (operator release) | RELEASED/operator_release | RELEASED/release | name only: expectation |

### B. The reply differs: the code and the stated design disagree
| scenario | step | expected | Takt |
|---|---|---|---|
| missed-then-ok | FAIL, score 0.05 | RECOVER | HOLD/unrecoverable (then the retry is REFUSED) |
| retry-storm | FAIL, score 0.1 | RECOVER, RECOVER, HOLD | HOLD/unrecoverable at the first result |
| unsure | OK, score 0.55 | HOLD/unsure | RECOVER/recoverable |

- **The cause:** `takt_verdict_from_score` (takt_checker.h) maps score ≥ 0.8 → WORKED, ≥ 0.2 → RECOVERABLE
  (retry from the checkpoint) and < 0.2 → FAILED (HOLD).
- **What the scenarios and the Devpost text (fri/devpost-v3.md lines 34-35) say:** a confident failure with budget
  left → RECOVER, and an unsure checker → HOLD and call a person. That matches the real-data three-way rule:
  "commit only when confident, reject only when confident, else send to a person".
- **Verdict:** the expectations match the public description; the code does not. Either the verdict mapping in
  takt-mgr changes (middle band → HOLD, low score with budget → RECOVER), or the Devpost text changes. That is Ikram's
  decision. Changing the code would also change the fault campaign's semantics: its CHECK verdicts go through the same
  function, and the campaign would need a rerun. Not changed tonight.

## The translation (wasm/wasm_api.c and tools/vectors_client.c, the same rules)
- **Steps and contract:** a step is a one-segment job. The contract is budget = deadline = takt_ms,
  attempts = retry_budget + 1, adaptive recovery, takt-mgr's plugin checker, HOLD_SAFE escalation.
- **Action ids:** a scenario action A names one attempt; in Takt an id names one command. So BEGIN = 2A and
  RESULT = 2A+1. A plain reuse of A would be refused (EEXIST).
- **Score:** replayed through the replayed-score checker, then `takt_verdict_from_score` with takt-mgr's thresholds.
  The outcome OK/FAIL is not used: on QNX the verdict comes from the checker's score, not the AI's claim.
- **Evidence age:** in the browser, the cell reading is stamped now − age. On QNX, plc-sim's sensors are frozen at
  t − age.
- **Role:** AI = uid 1000, OPERATOR = uid 0, through `takt_release_permitted()`. On QNX the security policy is also
  checked; the browser has no kernel.

## QNX runs (judge.sh): 1/9 on x86_64, 1/9 on aarch64le
- **Command:**
  `TAKT_SDP_EXEC="docker exec qnx-build" TAKT_SDP_MAP="<your path>:/home/<you>" ARCHES=<arch> ./judge.sh`.
  The SDP host tools run in the qnx-build container.
- **What judge.sh does:** each arch boots a fresh image built by mkqnximage from the local SDP. The image is deleted
  after the run; none is kept or shipped. takt-mgr runs its defaults plus `-c libtakt_score_checker.so`.
- **Output:** `experiments/evidence/judge_dec11/{x86_64,aarch64le}_vectors.txt` (the two arches are identical).
- **"1/9 scenarios match on QNX 8.0"** on both. Every step gives the same reply and reason as the browser core,
  except one:
  - **out-of-time, the RESULT at t = 60500:** the browser gives HOLD/budget; QNX gives REFUSED/budget.
  - **Why:** on QNX, takt-mgr's kernel timer pulse held the cell at the 60 s budget by itself, before the late
    RESULT arrived, so the RESULT is refused (the cell is already HOLD_SAFE, reason budget). The browser core has no
    clock and decides only when called.
  - **What that means:** the decision (hold, budget) is the same. Whether the expectation should accept REFUSED
    after a timer hold is Ikram's call; it was not changed.
- **Build note:** the two runs built plc-sim from the working tree, which then held takt-c5's uncommitted plc_sim.c
  changes (lease latch; diagnostic counter). takt-mgr, the core and the client were at c4949df / 64ed129.

---

## Round 9 (11 Dec): each failing scenario sorted, decided, and fixed only where the expectation was wrong

Kinds: **(a)** the reply is the same and only the reason name differs (the test double's names vs Takt's real
`takt_reason_t` names); **(b)** a different reply; **(c)** timing (QNX's timer acts first).

| scenario | kind | expected → Takt | wrong: code or expectation? | why |
|---|---|---|---|---|
| clean | a | COMMIT/verified → COMMIT/worked | expectation | Takt's name for a confirmed step is `worked`; same reply. |
| stale-sensor | a | HOLD/stale_evidence → HOLD/stale_sensor | expectation | Takt's name is `stale_sensor`; same reply and same rule (evidence older than 250 ms). |
| duplicate-id | a | DUPLICATE/duplicate_action → DUPLICATE/worked | expectation | A repeated action id gets the first reply back unchanged (EALREADY), so its reason is that reply's reason. Takt has no `duplicate_action` reason; the DUPLICATE reply itself says it was a repeat. |
| ai-release, result with no evidence | a | HOLD/no_evidence → HOLD/unrecoverable | expectation | With no evidence the score is 0, which is a FAILED verdict; Takt's reason for a FAILED hold is `unrecoverable`. Same reply. |
| ai-release, AI asks to release | a | REFUSED/not_authorised → REFUSED/unrecoverable | expectation | A refused call changes nothing, so the reply carries the cell's unchanged reason. The refusal is the REFUSED reply itself (EPERM on QNX). Takt's `not_authorised` exists only as a trace record for a refused RESULT (8a), not as a cell reason. |
| ai-release, operator releases | a | RELEASED/operator_release → RELEASED/release | expectation | Takt's name is `release`; same reply. |
| out-of-time | c (with an a-name) | browser HOLD/deadline → HOLD/budget; QNX REFUSED/budget | expectation (the name); the reply stays | In this cell the step's time and the job budget are the same setting (takt_ms), and the core checks the budget first, so the reason is `budget`. On QNX the kernel timer pulse holds the cell at the budget before the late result arrives, so the result is REFUSED; same decision. Browser expectation kept (HOLD), name fixed, and a `qnx_note` added. |
| missed-then-ok | b | RECOVER → HOLD/unrecoverable (then REFUSED) | **open: code vs public description** | Takt maps score < 0.2 → FAILED → HOLD. The scenario (and the Devpost text) want a confident failure with retries left → RECOVER. Not changed: round 9 allows only (a) name changes, and changing `takt_verdict_from_score` would change what the earlier fault campaign tested. Decision in section B above. |
| retry-storm | b | RECOVER, RECOVER, HOLD → HOLD/unrecoverable at the first result | **open** (same cause) | as missed-then-ok |
| unsure | b | HOLD/unsure → RECOVER/recoverable | **open** (same cause) | Takt maps 0.2 ≤ score < 0.8 → RECOVERABLE (retry). The scenario wants "can't tell → hold for a person". |

**Names changed in scenarios.json (`why` only; no reply, step or config changed):**
- `verified` → `worked` (clean, step 2)
- `stale_evidence` → `stale_sensor` (stale-sensor)
- `duplicate_action` → `worked` (duplicate-id, the repeat)
- `no_evidence` → `unrecoverable` (ai-release, the result)
- `not_authorised` → `unrecoverable` (ai-release, the AI's release)
- `operator_release` → `release` (ai-release, the operator's release)
- `deadline` → `budget` (out-of-time)

Left as the test double wrote them, in the open (b) scenarios: `retry_in_budget`, `verified` (missed-then-ok step 4),
`budget_spent`, `unsure`.

Other changes in scenarios.json: a `qnx_note` on out-of-time (new); the ai-release `qnx_note` corrected. It said the
refusal comes from the security policy; on judge.sh's plain images it comes from takt-mgr's operator-uid check
(`takt_release_permitted`), and on a policy image `takt:release` is required too.

**The app keyed to the real names** (`judge-app/public/js/app.js`): the step-contract rows and the operator screen's
plain text now use `worked`, `stale_sensor`, `budget` and `retries_exhausted` (was `verified`, `stale_evidence`,
`deadline` and `budget_spent`), which mean exactly the same. The rows `no_evidence`, `unsure` and `retry_in_budget`
describe the stated design, which the real core does not follow yet (kind b). They stay as written for Ikram's
decision, and never light up with the real core. The header copy ("retries a failed one … holds for a person when the
evidence isn't clear") also describes that design.

### Round 9 results (core sha256 `c678cfeb…`, same as 8a; scenarios.json with the names above)
- **Browser, `tests/run-vectors.mjs` on the real core: 6/9** (clean, out-of-time, hung-policy, stale-sensor,
  duplicate-id, ai-release). The 3 failures are the open (b) scenarios. Output:
  `experiments/evidence/judge_dec11/wasm_vectors_round9.txt`.
- **QNX, `judge.sh`: 5/9 on x86_64 and 5/9 on aarch64le**, identical step by step. The same 3 (b) scenarios fail, plus
  out-of-time at t = 60500: expected HOLD/budget, QNX REFUSED/budget. This is the timing case in its `qnx_note`: same
  decision, the kernel timer acted first. Images were built from the local SDP and deleted after each run. Outputs:
  `experiments/evidence/judge_dec11/{x86_64,aarch64le}_vectors_round9.txt`.
- **`tests/ui-smoke.mjs`** (real core: no test-double banner): runs to the end after one harness fix (its contract
  loop had no step cap and spun forever when no row lit; capped at 12 steps). The contract panel lights `worked`,
  `stale_sensor`, `budget`, `watchdog` in clean, stale-sensor, out-of-time and hung-policy; nothing in the three (b)
  scenarios; it hides when Takt is off. **Dial: hidden.** `runs/threshold_sweep_validation.json` (from the checker experiments;
  file, left alone) has a 13th row from another population (the R3 precision-push row: 11,842 steps, a text commit
  value), and the app hides the dial for any file that doesn't fit its 2,916-step shape, as designed. On a scratch copy
  without that one row the dial shows and moves:
  `dial opens on: the lines Takt uses … | 9 of 1427 (3.1 per 1,000 steps) | 1821 of 2916 (624.5 per 1,000 steps) | 569 of 1489`;
  `dial at 0: 0.50 | 185 of 1427 (63.4 per 1,000 steps) | 937 of 2916 (321.3 per 1,000 steps) | 1277 of 1489`;
  `dial back to Takt's lines: … | 9 of 1427 (3.1 per 1,000 steps) | pressed: true`. Outputs:
  `experiments/evidence/judge_dec11/ui_smoke_round9.txt`, `ui_smoke_dial_scratch_copy_round9.txt`.
- **The 8a story replay in the new app (headless Chrome):** 39 entries, "All 39 links check out"; one byte changed at
  entry 19 → "Chain broken at entry 19"; back → all 39 again. Run all: "6 of 9". No console errors.

---

## 12 Dec: the core now follows the published rule (Ikram's decision)

**Decision:** change the core to match the published rule (retry a confident failure, hold an unsure one); keep the
text and the scenarios as they are. **Why:** the (b) mismatches above were the code, not the scenarios. The Devpost
text, the scenarios and the real-data three-way rule all say "commit only when confident, hold when unsure, retry a
real failure while there's time", and the old mapping did the opposite in the middle band.

**The order now** (`qnx/src/takt_core.c` `result_apply`, the same source the wasm build compiles; score mapping in
`qnx/src/takt_checker.c` `takt_verdict_from_score`):
1. *(job budget spent → HOLD, budget: kept first. It is the cell's hard cycle limit; on QNX takt-mgr's kernel timer
   enforces it before any late result arrives, so browser and QNX give the same reason.)*
2. no evidence (no usable score) → HOLD, `no_evidence`
3. stale evidence (older than 250 ms) → HOLD, `stale_sensor`
4. score ≥ commit line → COMMIT, `worked`
5. fail line < score < commit line → HOLD, `unsure`
6. score ≤ fail line (a failure): past the step's time → HOLD, `deadline`; no retries left → HOLD, `budget_spent`;
   else → RECOVER, `retry_in_budget` (back to the last good step if its checkpoint is trustworthy, else HOLD,
   `checkpoint`)
7. an explicit FAILED a checker sends by RESULT is never retried → HOLD, `unrecoverable`

How this is read in Takt:
- **OK / FAIL:** "FAIL" is the checker's score at or below the fail line. The outcome field does not reach takt-mgr
  (CHECK carries the evidence window, and the checker scores it; since 8a the AI's own claim decides nothing). In every
  scenario the outcome agrees with the score.
- **A confirmed step reported after its step deadline** (but within the job budget) now commits; it used to hold. On
  QNX the timer pulse holds the cell at the deadline before such a report can arrive.

**No scenario expectation was edited.** Results on core sha256 `31eaf18f…` (built from `72a2362`):
- browser, `tests/run-vectors.mjs`: **7/9**; every reply matches.
- `judge.sh`: **6/9 on x86_64 and on aarch64le**; every decision matches; out-of-time is the timing case in its `qnx_note`.
- The steps that differ are reason names only, and the expectation holds the old names:
  - **ai-release**, result with no evidence: expected `unrecoverable`, Takt `no_evidence`. That expectation was renamed
    `no_evidence` → `unrecoverable` in round 9 to match the old core; the new core has `no_evidence` again.
  - **ai-release**, the AI's release: expected `unrecoverable`, Takt `no_evidence`. A refusal keeps the cell's reason,
    which is now `no_evidence`.
  - **missed-then-ok** step 4: expected `verified` (the test double's name), Takt `worked`, which is what `clean`
    expects for the same COMMIT.
  - Making all 9 match needs those three `why` names changed (`unrecoverable` → `no_evidence` twice,
    `verified` → `worked`). That is an expectation edit, so it was not made: Ikram's call.

Other checks on this core: plain images **173/173** (aarch64le, x86_64); security-policy images **169/169** (both;
policy md5 unchanged); a protected 100-fault batch on each plain guest **100/100**, 0 unsafe; `demo/story.sh` **12/12**
(the rollback is now a `retry_in_budget` RECOVER); the story replay re-exported (39 entries, verifies in the wasm core).
`ui-smoke.mjs`: every contract row lights for its scenario (`retry_in_budget` then `worked`; `retry_in_budget` then
`budget_spent`; `unsure`; `stale_sensor`; `budget`; `watchdog`) and the dial shows. Evidence:
`experiments/evidence/rule12/`, `experiments/evidence/judge_dec11/*rule12*`.

### 12 Dec: the last three names (approved by Ikram)
Changed in `scenarios.json`, `why` only. **Reason:** the core now emits these reasons by the published rule, and each
expectation held a name for the same reply that Takt does not use.
- ai-release, the result with no evidence: `unrecoverable` → `no_evidence`. Rule step 2; the round-9 rename to
  `unrecoverable` matched the old core.
- ai-release, the AI's release: `unrecoverable` → `no_evidence`. A refused call keeps the cell's reason, which is now
  `no_evidence`.
- missed-then-ok, step 4: `verified` → `worked`. Takt's name for a confirmed step, as `clean` already expects.

Results (core `31eaf18f…`): browser `run-vectors.mjs` **9/9**; `judge.sh` **8/9 on x86_64 and 8/9 on aarch64le**. The
one QNX difference is out-of-time (QNX's timer holds at the budget first, so the late result is REFUSED/budget, as
its `qnx_note` says). `ui-smoke.mjs`: every contract row lights for its scenario; the dial shows. Evidence:
`experiments/evidence/judge_dec11/*names*`.
