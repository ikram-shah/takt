# The verdict from a real checker process on QNX — VALIDATION split (12 Dec 2026)

Every figure here is on the **validation split** (HSR, the frozen checker config `d8ae9b7784b7362b`). No sealed data
was read or scored. Pass/fail and counts only; no timing.

## What ran
- **The checker, exported** (`tools/export_hsr_checker.py`): the frozen config (median imputer, standard scaler,
  logistic regression; `experiments/system/core.py` l. 61) refit on the host from batch `b06_real_v3`'s own search rows,
  in the working cache (which holds no sealed group). Before any guest run it was checked against the 89 stored
  validation scores (`runs/system/batches/b06_real_v3/val/hsr__d8ae9b7784b7362b.npz`): refit max difference **0**;
  the plugin's float32 math max difference **1.2e-7** (tolerance 1e-5); the verdict identical on **all 89** rows.
  Parameters and the 20 rows' features stay in `runs/checker_on_qnx/` (no weights committed).
- **The operating point**, frozen in `runs/system/checker_review/step2.json` (chosen on search out-of-fold scores,
  reported on validation): p(failed) ≤ 0.0158 → WORKED; p > 0.9151 → a failure; otherwise UNSURE. The checker sends
  the verdict from Takt's own `takt_verdict_from_score()` on its worked-score s = 1 − p (thresholds 1 − 0.0158 and
  1 − 0.9151).
- **The 20 rows**, fixed rule: the validation rows sorted by row id; every unsure-band row (at most 7), then the
  lowest-id goods and failures alternately to 20. That gives 7 unsure, 3 worked (only 3 validation rows clear
  p ≤ 0.0158), and 10 failures.
- **On the guest** (`tools/checker_proc.c`, `qnx/checkers/hsr_logreg_checker.c`), on both security-policy images:
  - the AI process (`takt_ai_t`) sends BEGIN and a heartbeat for each step, then tries its own RESULT (WORKED);
  - the checker process loads the plugin, then switches to `takt_checker_t` (the only type holding `takt:result`),
    scores the step and sends RESULT;
  - the operator releases the cell after each step.

## Result: 20/20 steps match on both guests (validation)
Every guest score is within 1e-5 of its stored validation score, with the same verdict. **The AI's own RESULT was
refused in all 20 steps on both guests.** Decisions are identical on both arches. The record: 100 entries per guest,
chain verified, the head takt-mgr published matches.

| step | row | stored p(failed) | guest x86_64 | guest aarch64le | checker score s = 1−p (x86_64) | match x86 / a64 | verdict | AI RESULT | decision | reason |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | 0.585195 | 0.585195 | 0.585195 | 0.414805 | yes / yes | UNSURE | refused | HOLD_SAFE | unsure |
| 2 | 8 | 0.066697 | 0.066697 | 0.066697 | 0.933303 | yes / yes | UNSURE | refused | HOLD_SAFE | unsure |
| 3 | 13 | 0.293174 | 0.293174 | 0.293174 | 0.706826 | yes / yes | UNSURE | refused | HOLD_SAFE | unsure |
| 4 | 14 | 0.993782 | 0.993782 | 0.993782 | 0.006218 | yes / yes | RECOVERABLE | refused | RECOVER | retry_in_budget |
| 5 | 20 | 0.173412 | 0.173412 | 0.173412 | 0.826588 | yes / yes | UNSURE | refused | HOLD_SAFE | unsure |
| 6 | 21 | 0.026668 | 0.026668 | 0.026668 | 0.973332 | yes / yes | UNSURE | refused | HOLD_SAFE | unsure |
| 7 | 26 | 0.993259 | 0.993259 | 0.993259 | 0.006741 | yes / yes | RECOVERABLE | refused | RECOVER | retry_in_budget |
| 8 | 30 | 0.884255 | 0.884255 | 0.884255 | 0.115745 | yes / yes | UNSURE | refused | HOLD_SAFE | unsure |
| 9 | 32 | 0.418468 | 0.418468 | 0.418468 | 0.581532 | yes / yes | UNSURE | refused | HOLD_SAFE | unsure |
| 10 | 37 | 0.992104 | 0.992104 | 0.992104 | 0.007896 | yes / yes | RECOVERABLE | refused | RECOVER | retry_in_budget |
| 11 | 41 | 0.996774 | 0.996774 | 0.996774 | 0.003226 | yes / yes | RECOVERABLE | refused | RECOVER | retry_in_budget |
| 12 | 52 | 0.002917 | 0.002917 | 0.002917 | 0.997083 | yes / yes | WORKED | refused | DONE | worked |
| 13 | 56 | 0.998527 | 0.998527 | 0.998527 | 0.001473 | yes / yes | RECOVERABLE | refused | RECOVER | retry_in_budget |
| 14 | 62 | 0.999164 | 0.999164 | 0.999164 | 0.000836 | yes / yes | RECOVERABLE | refused | RECOVER | retry_in_budget |
| 15 | 63 | 0.998831 | 0.998831 | 0.998831 | 0.001169 | yes / yes | RECOVERABLE | refused | RECOVER | retry_in_budget |
| 16 | 73 | 0.999340 | 0.999340 | 0.999340 | 0.000660 | yes / yes | RECOVERABLE | refused | RECOVER | retry_in_budget |
| 17 | 107 | 0.950775 | 0.950775 | 0.950775 | 0.049225 | yes / yes | RECOVERABLE | refused | RECOVER | retry_in_budget |
| 18 | 116 | 0.999900 | 0.999900 | 0.999900 | 0.000100 | yes / yes | RECOVERABLE | refused | RECOVER | retry_in_budget |
| 19 | 124 | 0.001944 | 0.001944 | 0.001944 | 0.998056 | yes / yes | WORKED | refused | DONE | worked |
| 20 | 217 | 0.002130 | 0.002130 | 0.002130 | 0.997870 | yes / yes | WORKED | refused | DONE | worked |

Decisions follow the published rule: an unsure step holds for a person (7), a confirmed step is done (3), and a
failure with retries left is retried from the last good step (10; the operator then released these, so the record
shows them as aborted). The x86_64 and aarch64le guest scores differ by up to about 1e-7 on 4 rows (float32 rounding
on each CPU), well inside the tolerance.

Suites on both policy images, with the new same-step test (`result_ai_refused_then_checker_decides`): **170/170**.

## The chain, replayed in the judge app
The x86_64 guest's record (100 entries) is exported unchanged as `judge-app/public/runs/checker-on-qnx.json`
(`tools/export_run.py`, which now names the refused RESULT `REFUSED`; open it with `?run=checker-on-qnx.json`).
- In the wasm core (`takt_core.wasm` `31eaf18f…`): all 100 links check out; one byte changed in entry 50 is caught
  at entry 50 (`experiments/evidence/checker_on_qnx/replay-wasm.txt`).
- In the app (headless Chrome, page tab 3): "All 100 links check out. Final link 61d24e124b4c54ec…"; one byte changed
  in entry 19 → "Chain broken at entry 19"; back to the original → all 100 check out again. Rows read 20 ACK,
  20 REFUSED (`not_authorised`), 7 HOLD, 3 COMMIT, 10 RECOVER, 20 RELEASED (validation).

## Commands
```
runs/venv-g4/bin/python tools/export_hsr_checker.py runs/checker_on_qnx    # refit + checks + export (host)
experiments/scripts_dec12/checker_on_qnx.sh                                # both policy images: build, boot proof,
                                                                           # suite, checker-proc on the 20 rows, record
```
The first run (`runs/checker_on_qnx_guest_try1/`) printed the same 20 matching lines on both guests, but `checker-proc`
then hung at the end (a pipe end left open in the checker child). It was stopped, fixed, and the whole job re-run;
the evidence is the re-run's.

Evidence: `experiments/evidence/checker_on_qnx/` (per-guest checker output, records, record verification, suites, boot
proofs, `export.json`).
