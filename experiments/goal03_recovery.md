# Goal 03, job B: scaled recovery study, PARTIAL result

**Status: stopped early, 2026-12-06 20:43, to free the host** (load ~16–29 with other jobs running).
**8,350 of the planned 10,200 episodes** (82%) were kept. Every episode that finished is in the data (0 broken
lines, 0 duplicate seeds); the 5 in-flight episodes were discarded. The run is resumable: rerunning
`takt.sim.goal03` per task skips finished seeds.

**Headline (quotable, partial):** *On 7 held-out MetaWorld tasks (4,840 episodes), a supervisor that
retries a failed segment rescued 9.4% of failures vs 3.1% for letting the policy keep going (paired p ≈ 3e-21),
or +2.8 finished parts per 100 attempts (53.3 → 56.1). Adaptive rollback was no better than a plain retry there
(9.4% vs 9.3%). The gain is almost all one task: drawer-open accounts for 134 of the 144 net extra rescues (+14.9 parts per 100). On the tuning task where
it was designed, ALOHA insertion, adaptive rollback rescues 26.0% of failures vs 4.6%, but that turns into only
+3.6 finished parts per 100.*

Protocol: [`goal03_protocol.md`](goal03_protocol.md), committed before any study episode. Full generated
tables: [`goal03_recovery_tables.md`](goal03_recovery_tables.md).

## Episodes per task (as kept)
| task | set | policy | episodes kept / planned | with a failure |
|---|---|---|---|---|
| ALOHA insertion | tuning | ACT | 1,500 / 1,500 | 1,252 |
| ALOHA transfer cube | tuning | ACT | 1,500 / 1,500 | 428 |
| MetaWorld pick-place | tuning | SmolVLA | **510** / 900 | 440 |
| MetaWorld peg-insert-side | held-out | SmolVLA | 900 / 900 | 682 |
| MetaWorld bin-picking | held-out | SmolVLA | 900 / 900 | 388 |
| MetaWorld drawer-open | held-out | SmolVLA | 900 / 900 | 291 |
| MetaWorld plate-slide | held-out | SmolVLA | 900 / 900 | 389 |
| MetaWorld coffee-push | held-out | SmolVLA | **708** / 900 | 295 |
| MetaWorld disassemble | held-out | SmolVLA | **513** / 900 | 260 |
| MetaWorld box-close | held-out | SmolVLA | **19** / 900 | 14 |
| **total** | | | **8,350 / 10,200** | 4,439 |

Box-close has only 19 episodes and **can't be evaluated**. It's still in the pooled numbers, which it barely
moves. Pick-place, coffee-push and disassemble are partial but large enough for wide CIs.

## Failures rescued (paired arms from one snapshot at the first failure; Wilson 95% CI)
| task | set | control | plain retry | adaptive rollback | adaptive vs control (only A / only C, exact McNemar p) |
|---|---|---|---|---|---|
| aloha:insertion | tuning | 4.6% [3.5–5.9] | 12.1% [10.4–14.1] | 26.0% [23.7–28.5] | 298 / 29, p=2.1e-57 |
| aloha:transfer_cube | tuning | 67.3% [62.7–71.6] | 14.5% [11.5–18.1] | 51.2% [46.4–55.9] | 75 / 144, p=3.6e-06 |
| metaworld:pick-place-v3 | tuning | 0.5% [0.1–1.6] | 0.9% [0.4–2.3] | 1.1% [0.5–2.6] | 3 / 0, p=0.25 |
| metaworld:peg-insert-side-v3 | held-out | 6.7% [5.1–8.9] | 5.4% [4.0–7.4] | 4.4% [3.1–6.2] | 14 / 30, p=0.023 |
| metaworld:bin-picking-v3 | held-out | 4.1% [2.6–6.6] | 1.0% [0.4–2.6] | 0.8% [0.3–2.2] | 3 / 16, p=0.0044 |
| metaworld:drawer-open-v3 | held-out | 0.3% [0.1–1.9] | 41.6% [36.1–47.3] | 46.4% [40.7–52.1] | 135 / 1, p=3.1e-39 |
| metaworld:plate-slide-v3 | held-out | 0.3% [0.0–1.4] | 4.6% [2.9–7.2] | 4.6% [2.9–7.2] | 17 / 0, p=1.5e-05 |
| metaworld:coffee-push-v3 | held-out | 2.4% [1.2–4.8] | 11.2% [8.1–15.3] | 10.2% [7.2–14.1] | 24 / 1, p=1.5e-06 |
| metaworld:disassemble-v3 | held-out | 0.8% [0.2–2.8] | 0.0% [0.0–1.5] | 0.0% [0.0–1.5] | 0 / 2, p=0.5 |
| metaworld:box-close-v3 | held-out | 0.0% [0.0–21.5] | 14.3% [4.0–39.9] | 7.1% [1.3–31.5] | 1 / 0, p=1 |
| tuning (pooled) | pooled | 16.4% [14.9–18.0] | 10.3% [9.1–11.6] | 25.9% [24.1–27.9] | 376 / 173, p=2.7e-18 |
| held-out (pooled) | pooled | 3.1% [2.5–3.9] | 9.3% [8.2–10.5] | 9.4% [8.2–10.6] | 194 / 50, p=3.3e-21 |

## Finished parts per 100 attempts, and scrap avoided vs control

Attempt = episode. Scrap = not finished by the end of the arm; HOLD_SAFE stops count as scrap (no rework credit). Std = within the standard horizon (ALOHA 400 / MetaWorld 500 steps); ext = within the extended 2× limit.

| task | control finished/100 (std · ext) | plain (std · ext) | adaptive (std · ext) | plain scrap avoided/100 (std · ext) | adaptive scrap avoided/100 (std · ext) |
|---|---|---|---|---|---|
| aloha:insertion | 15.7 · 19.6 | 15.5 · 20.1 | 15.5 · 23.2 | -0.1 · +0.5 | -0.1 · +3.6 |
| aloha:transfer_cube | 84.1 · 87.4 | 74.3 · 74.8 | 71.7 · 84.7 | -9.8 · -12.6 | -12.3 · -2.7 |
| metaworld:pick-place-v3 | 14.1 · 14.1 | 14.5 · 14.5 | 14.7 · 14.7 | +0.4 · +0.4 | +0.6 · +0.6 |
| metaworld:peg-insert-side-v3 | 27.3 · 27.7 | 26.3 · 26.3 | 25.7 · 25.7 | -1.0 · -1.3 | -1.7 · -2.0 |
| metaworld:bin-picking-v3 | 56.9 · 58.7 | 56.9 · 57.3 | 56.9 · 57.2 | +0.0 · -1.3 | +0.0 · -1.4 |
| metaworld:drawer-open-v3 | 67.8 · 67.8 | 81.1 · 81.1 | 82.7 · 82.7 | +13.3 · +13.3 | +14.9 · +14.9 |
| metaworld:plate-slide-v3 | 56.8 · 56.9 | 58.8 · 58.8 | 58.8 · 58.8 | +2.0 · +1.9 | +2.0 · +1.9 |
| metaworld:coffee-push-v3 | 59.3 · 59.3 | 62.3 · 62.3 | 61.9 · 61.9 | +3.0 · +3.0 | +2.5 · +2.5 |
| metaworld:disassemble-v3 | 49.3 · 49.7 | 49.3 · 49.3 | 49.3 · 49.3 | +0.0 · -0.4 | +0.0 · -0.4 |
| metaworld:box-close-v3 | 26.3 · 26.3 | 36.8 · 36.8 | 31.6 · 31.6 | +10.5 · +10.5 | +5.3 · +5.3 |
| tuning (pooled) | 44.7 · 47.8 | 40.5 · 42.7 | 39.4 · 48.3 | -4.2 · -5.1 | -5.2 · +0.5 |
| held-out (pooled) | 52.8 · 53.3 | 56.0 · 56.1 | 56.1 · 56.1 | +3.1 · +2.8 | +3.2 · +2.8 |

## Completion vs task length, and how failures end
See the generated tables, [`goal03_recovery_tables.md`](goal03_recovery_tables.md): completion vs median
successful episode length and segment count, and per task how each arm's failed episodes ended. On these
partial data there's no clear trend with task length: the largest gain (drawer-open, 2 segments, ~95 steps)
and the losses (peg-insert, transfer cube) sit at similar lengths.

## What the data says
1. **Supervision helps when the failure leaves something to retry.** Held-out pooled rescue triples over doing
   nothing (3.1% → 9.4%), but the absolute numbers are small, and 134 of the 144 net extra rescues (93%) come from one task
   (drawer-open). Without it, the held-out gain is marginal.
2. **Adaptive rollback is not better than a plain retry on held-out tasks** (9.4% vs 9.3%, p = 0.93). Most
   calibrated MetaWorld segmentations have 1–2 segments, so there's rarely an earlier lost goal to roll back to.
   Adaptive beats plain only on the tuning tasks (ALOHA insertion 26.0% vs 12.1%), which is where it was designed.
3. **Rescue isn't the same as finished parts.** On ALOHA insertion, adaptive rescues 5.7× more failures than
   control, but finishes only +3.6 parts per 100, because rescued episodes mostly fail later at insert.
4. **Supervision can cost parts.** On transfer cube, simply letting the policy continue finishes more
   (control rescues 67.3% vs adaptive 51.2%); the supervisor's early HOLD_SAFE stops cost 2.7–12.3 parts per
   100. On peg-insert-side, supervised arms are also slightly worse (−1.0 to −2.0).
5. **Horizon.** The extended 2× limit matters for ALOHA (adaptive insertion 15.5 → 23.2 per 100 only with it),
   but hardly for MetaWorld (supervised completions happen within 500 steps). Bin-picking is horizon-bound by
   construction: its single calibrated segment has a 508-step budget, so most arms run out of steps; it says
   little about the strategy.

## Deviations from the protocol (all logged in its §9 or DECISIONS.md)
- Stopped at 8,350 of 10,200 episodes (82%). Box-close isn't evaluable (19 episodes); 3 tasks are partial.
- MetaWorld lazy-render fast path (checked behaviour-identical); workers single-threaded and sharded by seed.
- A MetaWorld seed's exact trajectory depends on the worker's history (state carried across resets). Paired
  arms are unaffected.
- LIBERO skipped (lerobot pins it to Linux); PushT skipped (no task-generic segment signals). No policy was
  skipped for licence reasons (all Apache-2.0).

## Reproduce / resume
```sh
MUJOCO_GL=glfw .venv/bin/python -m takt.sim.goal03 --task metaworld:box-close-v3 --episodes 900   # resumes
.venv/bin/python -m takt.sim.goal03_analyze                                                         # tables
```
Raw episodes: `runs/goal03/study/*.jsonl` (git-ignored).
