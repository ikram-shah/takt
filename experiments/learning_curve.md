# Per-cell learning curve, in shift terms

2026-12-07. Post-exam: dev and new held-out splits only. The sealed exam was untouched and Kinova stays sealed.
The protocol was locked in DECISIONS.md and committed (b1973a4) before the run. Ran on the host under `nice`
with 3 threads (total 3 min; no cell needed the 30-min cut).

**Method.**
- **Training:** each cell's own checker is trained on n of its own cycles (5 resamples per point).
- **Cut:** set for about 5% false alarms from the good cycles inside those n (conformal, out-of-fold).
- **Scoring:** each point is scored on held-out runs of the same cell. Counts are means over the resamples,
  with 95% bootstrap CIs over held-out runs.
- **Cycles by cell:**
  - REASSEMBLE dev: one action segment, held out by recording.
  - Handover HSR: one handover trial.
  - DROID labs: one episode, held out by scene.

Chart: `evidence/learning_curve/learning_curve.png`. Data: `evidence/learning_curve/learning_curve.json`.

![learning curve](evidence/learning_curve/learning_curve.png)

## 1. Measured points (held-out caught of failures, flagged of good)
Points marked † are **over the false-alarm budget** (> 6%). Their catch is bought with extra false alarms, and
they are not comparable to the others.

| cell (train pool → runs out at) | n = 50 | 100 | 200 | 400 | 700 | 1000 |
|---|---|---|---|---|---|---|
| **REASSEMBLE dev** (2,076; none) | 7.4/70, 29.6/736 | 7.2/70, 8.2/736 | 30.6/70, 18.2/736 | 37.4/70, 19.2/736 | 51.0/70, 19.0/736 | **56.6/70 (73–88%), 23.4/736** |
| **Handover Toyota HSR** (311; runs out before 400) | 84.8/102, 12.8/32 † | 58.2/102, 0.8/32 | 72.2/102, 2.2/32 † (6.9%) | — | — | — |
| **DROID RAIL** (486; before 700) | 60.2/103, 36.8/111 † | 20.4/103, 1.0/111 | 34.0/103, 2.4/111 | **58.2/103 (48–65%), 4.6/111** | — | — |
| **DROID TRI** (501; before 700) | 37.0/73, 34.6/126 † | 16.4/73, 3.4/126 | 29.8/73, 8.0/126 † (6.3%) | **32.2/73 (34–53%), 5.0/126** | — | — |
| **DROID RPL** (581; before 700) | 25.8/46, 14.8/68 † | 14.2/46, 6.2/68 † | 22.0/46, 5.0/68 † | 28.0/46, 6.6/68 † | — | — |

- **Where cells run out:** HSR has 311 training cycles, so the curve stops at 200. The DROID labs have 486–581,
  so they stop at 400. Only REASSEMBLE reaches 1,000. (The DROID cells are my 700-episode samples per lab; the
  labs hold more episodes in the bucket.)
- **At n = 50 the cut can't be trusted:** about 13–30 good cycles is too few to set a 5% cut. All four smaller
  cells flag 22–40% of good runs there.
- **RPL never gets inside the budget** (7–22% false alarms at every size).

## 2. Shift terms (real failure rate p; 428 cycles per shift)
Formulas, per point:
- **missed failures per 1,000 cycles** = 1000 · p · (1 − catch);
- **reset-free shift share** = (1 − p · (1 − catch))^428.

**Assumption:** each cycle fails, and is flagged, independently of the others. Real failures cluster (a
worn tool, a bad batch), so the true share of reset-free shifts can be higher or lower than this.

| cell | p (real) | best in-budget point | missed per 1,000 cycles | reset-free shifts (independence) | catch needed for 50% / 90% reset-free shifts |
|---|---|---|---|---|---|
| REASSEMBLE dev | 0.104 (299/2,882) | n=1000: 56.6/70 | **19.9** (CI 12.1–28.3) | 0.02% | 98.4% / 99.8% |
| Handover HSR | 0.733 (326/445, curated) | n=100: 58.2/102 | 314.6 | ~0 | 99.8% / 99.97% |
| DROID RAIL | 0.344 (2,961/8,598) | n=400: 58.2/103 | 149.8 | ~0 | 99.5% / 99.9% |
| DROID TRI | 0.087 (1,756/20,123) | n=400: 32.2/73 | 48.8 | ~0 | 98.2% / 99.7% |
| DROID RPL | 0.223 (588/2,642) | no in-budget point | (87.1 at 9.7% false alarms) | ~0 | 99.3% / 99.9% |

**In shift terms, no cell is close.** At these failure rates, a reset-free 428-cycle shift needs about 98–99.8%
catch, and the best measured point is 81% (REASSEMBLE at 1,000 cycles). The checker cuts missed failures (e.g.
REASSEMBLE from 93 to 20 per 1,000 cycles as its training grows). It does not make shifts reset-free. Failure
rates this high also mean these are test-bench task mixes, not a tuned production line.

## 3. Where each cell is heading by 1,000 cycles
- **Locked fit (catch = c∞ − a·n^−b): unreliable here, reported as declared.** The over-budget n=50 points inflate
  catch at the start and bend the fits flat:
  - HSR: c∞ 0.70.
  - RAIL: c∞ 0.42, below its own measured 0.57.
  - TRI: c∞ 0.40.
  - RPL: c∞ 1.0 with b = 0.08, which means nothing.

  On REASSEMBLE the fit gives 0.72 at n=1,000 against a measured 0.81. I would not quote any of these.
- **Sensitivity check, not locked: catch gained per doubling of cycles.** This is a straight line in log2(n),
  fitted on in-budget points only:
  - **REASSEMBLE:** +17.6 points per doubling, and 0.80 at 1,000. That is measured, not projected: 56.6/70 =
    0.81. The curve has not flattened yet.
  - **RAIL:** +18.3 points per doubling over 100–400. **Projection** to 1,000: about 0.79 catch, which is about
    72 missed failures per 1,000 cycles.
  - **TRI:** +10.8 points per doubling, from 2 in-budget points only. **Projection** to 1,000: about 0.58 catch,
    which is about 37 missed per 1,000 cycles.
  - **HSR:** one in-budget point, so no projection.
  - **RPL:** no in-budget point, so no projection.

  A straight line in log(n) cannot keep rising forever, so treat these as optimistic upper guides, not
  forecasts. Even the optimistic RAIL and TRI projections are far from the 98–99.8% needed for reset-free shifts.

## Bottom line
- **The trend is real.** More of a cell's own cycles keep paying off. REASSEMBLE goes from about 7/70 to 57/70
  caught between 100 and 1,000 cycles, at 1–3% false alarms, and has not flattened by 1,000.
- **What it buys:** fewer missed failures per 1,000 cycles.
- **What it doesn't:** reset-free shifts. Those need about 98–99.8% catch at these failure rates. That is not
  in reach of these data sizes, and claiming otherwise would be a projection far past the data.
