# Plateau — can the checker reach 97–99.9% caught at under 1% false alarms?

2026-12-07. Two lanes. Lane A is real data; lane B is
**SIMULATION** (a parametric trace generator, not physics), and every lane-B number is labelled as such.
- **Locked first:** every rule, seal and final protocol was locked in DECISIONS.md and committed before it ran.
- **Sealed sets:** each lane had a fresh sealed test, recorded with SHA-256 at sealing (the list itself names sealed episodes, so it isn't published). Both were
  guarded by `experiments/plateau/check_seal.py`, which reported "SEAL OK" before the final run, and both were
  scored **once**.
- **Bar (Ikram):** **97–99.9% of failures caught at under 1% false alarms, on 10,000+ records.**

## Headline: against the bar (counts first; 95% CIs)

| set | records | caught at the 1% cut | flagged | meets the bar? | caught at the 5% cut | flagged |
|---|---|---|---|---|---|---|
| **SIMULATION, sealed test** (high noise, 2 unseen failure types) | 10,000 | **1,674 / 2,000 = 83.7% (82.1–85.3)** | 67 / 8,000 = 0.84% | **no** | 1,788 / 2,000 = 89.4% | 345 / 8,000 |
| ↳ SIMULATION, seen failure types only | 9,200 | **1,175 / 1,200 = 97.9%** | 67 / 8,000 = 0.84% | **yes, at the low end** | 1,193 / 1,200 = 99.4% | 345 / 8,000 |
| ↳ SIMULATION, unseen types (jammed 400/400, slip 99/400) | 8,800 | 499 / 800 = 62.4% | 67 / 8,000 | no | 595 / 800 | 345 / 8,000 |
| **Real, sealed DROID ILIAD** (per-cell checker, 30% of scenes held out) | 835 | 144 / 408 = 35.3% (28.5–41.8) | 2 / 427 | no | 213 / 408 = 52.2% | 13 / 427 |
| **Real, sealed DROID IPRL** (same) | 612 | 115 / 290 = 39.7% (31.7–48.4) | 2 / 322 | no | 157 / 290 = 54.1% | 16 / 322 |
| Real, dev CV: REASSEMBLE non-exam (F/T) | 4,586 | 353 / 474 = 74.5% | 48 / 4,112 = 1.2% | no | 398 / 474 = 84.0% | 247 / 4,112 |
| Real, dev CV: Handover HSR (F/T) | 445 | 215 / 326 = 66.0% | 1 / 119 | no | 244 / 326 = 74.8% | 2 / 119 |
| Real, dev CV: DROID, 7 unsealed labs (proprio only) | 9,772 | 1,520 / 6,235 = 24.4% | 25 / 3,537 | no | 3,131 / 6,235 = 50.2% | 120 / 3,537 |
| **Real, all dev CV pooled** | **14,803** | **2,088 / 7,035 = 29.7%** | 74 / 7,768 | no | 3,773 / 7,035 = 53.6% (51.6–55.8) | 369 / 7,768 |

**The bar is met only in simulation, and only for failure types the checker was trained on.** There it catches
97.9% at 0.84% false alarms, even at a noise level it never saw. On **real data no cell comes close.** Force-sensed
REASSEMBLE is the best at 74.5% at 1.2%. Sealed DROID labs reach 35–40% at under 1%.
- **Secondary sealed variant** (pooled model, recalibrated from 50 good runs of the new lab) at 1%: ILIAD 181/408
  at 19/427 flagged (4.4%, over budget); IPRL 144/290 at 3/322.
- **Simulation SHA-256 and data size:** the generator is `16e0c70c…` (frozen in commit 0cf2486 before any
  training); dev has 40,000 cycles and the sealed test 10,000.

## What matters on a line: bad parts still passing after one Takt retry, per 1,000 cycles
**Formula:** passing = 1000·p·(1−c)·(1 + c·r). Here p is the cell's real failure rate and c is catch at the cut.
r is the chance a retried step fails again, under two assumptions:
- **r = p:** the retry is an independent fresh attempt.
- **r = 0.763:** measured in the day-1 sim, where 119/156 retries failed again (pessimistic).

The formula also assumes cycles are independent. False stops per 1,000 = 1000·(1−p)·false-alarm rate.

| cell | p | no checker: bad parts per 1,000 | at the 1% cut: passing (independent / pessimistic) | false stops | at the 5% cut: passing | false stops |
|---|---|---|---|---|---|---|
| REASSEMBLE (dev) | 0.106 | 106 | **29 / 43** | 10 | **19 / 28** | 54 |
| Handover HSR (dev) | 0.733 | 733 | 370 / 375 | 2 | 285 / 290 | 5 |
| DROID 7 labs (dev) | 0.162 | 162 | 127 / 145 | 6 | 87 / 112 | 28 |
| DROID ILIAD (sealed) | 0.385 | 385 | 283 / 316 | 3 | 221 / 258 | 19 |
| DROID IPRL (sealed) | 0.227 | 227 | 149 / 178 | 5 | 117 / 147 | 38 |
| SIMULATION (sealed) | 0.20 | 200 | 38 / 53 | 7 | 25 / 36 | 35 |

- **What the checker plus one retry does:** it cuts bad parts passing by roughly 2–5× (REASSEMBLE: 106 → 29 per
  1,000 at the 1% cut).
- **What it doesn't:** reach line-quality levels. The dataset failure rates (10–73%) are test-bench mixes, far
  above a tuned production line.

## 1. Error analysis (rules locked before counting)
The misses below are the cross-check misses at the 5% cut: 76 for REASSEMBLE, 82 for HSR, and the 3 sampled DROID labs.

| cell | misses | label noise | too-short window | evidence only after the step | near threshold (score ≥ 80th pct of good) | signal not in features |
|---|---|---|---|---|---|---|
| REASSEMBLE | 76 | 1 ("No action" labelled failed) | 0 | **56** (the operator immediately retried) | 16 | 3 |
| Handover HSR | 82 | n/a | 0 | n/a | 34 | 48 |
| DROID RAIL / RPL / TRI | 130 / 126 / 179 | n/a | 0 / 0 / 4 | n/a | 67 / 67 / 103 | 63 / 59 / 72 |

- **REASSEMBLE misses are not clean misses.** 57 of 76 failures were retried by the operator right after, and 61
  of 76 score in the top 20% of good runs. But "retried" doesn't separate them: 285 of the 398 *caught* failures
  were also retried. The failure shows in **what happens next**, not in the step's own force, joint or gripper
  trace. A deployed checker can't use "the operator retried" as a signal.
- **HSR misses:** 46 of 82 are **robot→human drops**. Once the robot releases, its wrist F/T and joints can't see
  the human drop the object. That signal isn't in the robot's sensors.
- **Label fixes:** the only rule that qualified ("No action" can't fail; a failed pick followed by a successful
  insert of the same part) hit **1 of 474** REASSEMBLE failures. So label noise is not the bottleneck, and no
  relabelled variant was worth running.

## 2. Rounds (dev only; keep rules locked before each)
**Lane A, real.** Keep rule: at the 1% cut no touched cell catches fewer, at least one catches more, and realised
false alarms rise ≤ 0.2 pts. Counts are at the 1% cut.

| round | change | REASSEMBLE | HSR | DROID (7 labs) | kept |
|---|---|---|---|---|---|
| A0 | current checkers (r7, r2 HSR, per-cell DROID) | 353/474 @ 48 | 215/326 @ 1 | 1,520/6,235 @ 25 | baseline |
| A1 | rich trace features (quantiles, FFT bands, time-of-extremes, quarter stats) | 353 @ 45 | **211** @ 0 | — | no |
| A2 | bagged ensemble of 5 GBMs | — | 217 @ 1 | 1,653/6,235, but CLVR 138→**133**, GuptaLab flags 9→**56** | no |
| A3 | frozen Chronos-Bolt-small trace embeddings (Apache-2.0) | **360** @ 49 | **192** @ 0 | — | no |

The lane A loop stopped after three rounds in a row without a keep. Two partial gains failed the rule because
another cell dropped: **Chronos helped REASSEMBLE (+7)** and **bagging helped the large DROID labs** (RAIL +74,
TRI +41).

**Lane B, SIMULATION.** Keep rule: 5-fold CV caught at 1% up, with realised false alarms ≤ 1.2%, and the
leave-one-failure-type-out total not lower.

| round | change | CV caught @1% (of 8,000) | flagged (of 32,000) | leave-one-type-out @1% (dropped / half / misaligned) | kept |
|---|---|---|---|---|---|
| s0 | GBM on window stats | 7,004 | 355 | 15 / 1,016 / 2,114 | baseline |
| **s1** | rich trace features | **7,986** | 329 | 813 / 1,610 / 2,666 | **yes (final)** |
| s2 | + good-runs-only novelty (equal-weight fusion) | 7,969 | 312 | **2,156** / 1,610 / 2,667 | no |
| s3 | + novelty with an 80/20 budget split | 7,979 | 312 | **2,171** / 1,610 / 2,667 | no |
| s4 | bagged ensemble of 5 GBMs | 7,962 | 217 | 932 / 14 / 2,666 | no |

The sim loop also stopped after three rounds in a row without a keep.
- **The novelty rounds (s2, s3) almost tripled catch on an unseen failure type.** The rule only counts seen-type CV,
  so they were reverted, and the sealed test's unseen **slip** type was then caught only 99/400.
- **This is the clearest lesson:** to reach the bar on failures nobody has labelled yet, a good-runs-only novelty
  component is needed, and the keep rule should score it.

**Not done:**
- **Sequence models on raw traces (1D CNN / transformer):** goal 02's small CNN and GRU were far below GBM
  (AUROC 0.58/0.68), and the three-round stop came first.
- **DROID image embeddings (DINOv2 / SigLIP):** they need each episode's camera MP4s, tens of MB × 9,000+
  episodes, which is terabytes. That's not $0-feasible here.
- **DROID trace-level features:** only summary features were stored for DROID.

## 3. Why the bar isn't reached on real data (evidence)
1. **The missing information isn't in the step's own sensors.** 56 of 76 REASSEMBLE misses show their failure only
   in the next step. 46 of 82 HSR misses are drops after the robot let go.
2. **Seen-type failures overlap good runs.** On the cross-check scores, catching 95% of REASSEMBLE failures costs
   **902 of 4,112** good steps flagged (22%), and 95% of HSR costs **56 of 119** (47%). Neither richer features,
   ensembles nor a frozen time-series encoder moved that overlap.
3. **No force/torque in DROID.** Proprioception alone catches about 24% at 1%. The operator's "not successful" flag
   often marks task-level outcomes that motion data doesn't show.
4. **The sim shows what *would* work:** distinct, sensor-visible failure signatures (sim seen types: 97.9% at 0.84%)
   plus a novelty component for unseen types. Real data has the first only partly, and nobody has tried the
   second at scale.

## 4. Data scale
- **Real:** 14,803 records (7,035 failures, 7,768 successes) across REASSEMBLE, HSR and 7 DROID labs in dev CV, plus
  1,447 sealed DROID test episodes (ILIAD, IPRL). DROID exam labs and Kinova were untouched.
- **SIMULATION:** 40,000 dev + 10,000 sealed cycles.

Evidence: `experiments/evidence/plateau/` (final_result.json, A0–A3, s0–s4, error_analysis.json,
retry_outcome.json, cross_check_all.json).

---

# Plateau v2 (2026-12-08): good-runs-only checker, unseen-type keep rule, next-step check

Everything was locked in DECISIONS.md before it ran. Both lanes got fresh sealed sets, recorded with SHA-256 in
sealing; `check_seal_v2.py` reported "SEAL v2 OK" before the single final run. Every simulation number is
labelled **SIMULATION**. The bar is unchanged: **97–99.9% caught at under 1% false alarms.** The "1% point" uses
a cut set at 0.9%, so realised false alarms land under 1%.

## Headline: sealed v2, run once (counts first; 95% CIs)

| sealed set | caught at the 1% point | good flagged | meets the bar? | caught at 5% | good flagged |
|---|---|---|---|---|---|
| **SIMULATION v2** (10,000 cycles; high noise; jammed and slip never in training) | **1,997 / 2,000 = 99.85% (99.65–100)** | **1,250 / 8,000 = 15.6%** | **no**: catch yes, false alarms far over | 1,998 / 2,000 | 1,979 / 8,000 |
| ↳ SIMULATION by type, 1% point | half-seated 334/334, misaligned 334/334, dropped 332/333, popped 331/333, **jammed 333/333, slip 333/333** | | | | |
| **REAL, fresh DROID** (AUTOLab, REAL, WEIRD, RAD: non-exam episodes; per-cell checker; 30% of scenes held out) | **72 / 453 = 15.9% (12.6–19.2)** | 10 / 610 = 1.6% | **no** | 168 / 453 = 37.1% | 36 / 610 |
| ↳ by lab, 1% point | AUTOLab 20/130 @ 2/179 · REAL 10/61 @ 0/84 · WEIRD 41/187 @ 8/191 · RAD 1/75 @ 0/156 | | | | |
| ↳ pooled-model variant (cut from 50 good runs of the lab), 1% point | AUTOLab 22/130 · REAL 15/61 · WEIRD 1/187 · RAD 6/75 | 5 / 610 | no | | |

**What this shows:**
1. **SIMULATION: the checker now finds every failure type, including two it never saw, but its cut breaks under a
   noise shift.** On dev (low and mid noise) the same checker caught 7,998/8,000 known-type and 7,999/8,000
   unseen-type failures at 270/32,000 good flagged (0.84%). On the sealed high-noise test, good runs score higher
   and 15.6% of them cross the cut. **The bar needs both catch and calibration**: catch was met, calibration
   under a new noise level was not. This failure only became visible because the sealed test held out a noise
   level.
2. **REAL DROID (proprioception only): 16% at under 2%.** That is far from the bar and below DROID dev (24% at the 1%
   point), with each lab training on only about 700 episodes. Nothing tried in v2 changed the DROID checker.

## Bad parts still passing after one Takt retry, per 1,000 cycles
Formula: 1000·p·(1−c)·(1 + c·r), with r = p (independent retry) or r = 0.763 (day-1 sim). False stops per 1,000 =
1000·(1−p)·false-alarm rate. Cycles are assumed independent.

| set | p | no checker | 1% point: passing | false stops | 5%: passing | false stops |
|---|---|---|---|---|---|---|
| SIMULATION sealed v2 | 0.20 | 200 | **0.4 / 0.5** | **125** | 0.2 / 0.4 | 198 |
| REAL DROID sealed v2 (4 labs) | 0.31 | 311 | 275 / 294 | 11 | 219 / 251 | 41 |
| REAL REASSEMBLE dev (B0; no operator signal) | 0.106 | 106 | 30 / 43 | 9 | 19 / 28 | 54 |

In simulation almost nothing bad passes, but the line would stop 125 times per 1,000 cycles on good parts.

## Rounds (dev only; keep rule v2: known-type CV + unseen-type leave-one-out at the 1% point, false alarms < 1%, no type down > 2%)
**SIMULATION v2** (dev: 40,000 cycles; types half-seated, misaligned, dropped, popped):

| round | change | known caught / 8,000 | good flagged / 32,000 | unseen (leave-one-out) / 8,000 | kept |
|---|---|---|---|---|---|
| v0 | rich step features (= s1) | 5,738 (popped **17/2,000**: invisible in the step) | 268 | 2,247 | baseline |
| v1 | + verify tap (next-step check) | 7,997 (popped 1,997) | 74 | 7,996, but leave-one-out flagged ~4,831 | no (calibration drift, below) |
| **v2** | v1 + split-conformal calibration | **7,998** | **270** | **7,999** at ~291 | **yes, final** |
| v3 | v2 + good-runs-only novelty (80/20) | 7,998 | 276 | 7,999 | no (tie) |

**Calibration finding (dev):** v1's false-alarm jump came from setting the cut on inner-fold models and applying
it to a separately trained model. Above 10,000 rows, scikit-learn's HistGBM turns on early stopping, so the models
end up with different score scales. Split-conformal fixes this by setting the cut from the same model. This
weakness also affected the earlier rounds' calibration. The sealed run then exposed a second, different drift:
a noise level never seen in training.

**REAL v2** (dev CV; REASSEMBLE types = verb, HSR types = outcome). Counts are at the 1% point.

| round | change | REASSEMBLE known / unseen (of 474) · flagged | HSR known / unseen (of 326) · flagged | DROID 7 labs (of 6,235) | kept |
|---|---|---|---|---|---|
| B0 | current checkers | 351 / 130 · 43 of 4,112 | 215 / 175 · 1 of 119 | 1,467 | baseline |
| C1 | + good-runs-only novelty, all cells | 342 / **195** · 37 | 217 / 175 · **4 of 119** | 1,323 | no |
| **C2** | + next-step features (REASSEMBLE) | **442** / 166 · 38 | — | — | **kept by the rule, but operator behaviour** (below) |
| C4 | C2 + novelty, REASSEMBLE only | 437 / **224** · 36 (unseen insert 12 → **82**/239; unseen pick 65 → 58) | — | — | no (pick fell 7.4%) |
| C3 | + post-release head-camera embeddings (HSR) | — | 212 / 177 · 0 of 119 (drops 45 → 46 of 124) | — | no |

- **Next-step check, leak control.** All of C2's +91 extra REASSEMBLE catches are on failures the operator
  immediately retried. On the 132 failures the operator did **not** retry, C2 catches 108, against 109 before. In
  teleoperated data the next step carries the operator's reaction, not physics. **An autonomous cell would not
  have this signal, so C2 is not a valid robot-side gain.** The REASSEMBLE number to quote stays B0's 351/474.
- **The good-runs-only checker (novelty)** is the clearest real gain on unseen types:
  - REASSEMBLE unseen-type catch rose 130 → 195 (C1) and 166 → 224 (C4); unseen inserts alone went 12 → 82 of 239.
  - It was not kept. On HSR (only ~95 good runs per fold) its share of the budget can't be set finer than the
    highest good score, so false alarms rose to 4 of 119. On the large DROID labs it displaced catches.
  - On REASSEMBLE it was dropped by the per-type limit (unseen pick fell 65 → 58).
- **Head camera for HSR drops:** a frozen whole-frame embedding barely moved drops (45 → 46 of 124). The falling
  object is a few pixels in a head-camera frame; the evidence region would have to be cropped first.

## Why the bar is still not met
1. **SIMULATION:** catch is solved, including for types never seen in training. The cut doesn't hold when the
   sensor noise changes. A deployed cell would need its cut re-set from good runs at its own noise level
   (per-cell calibration), or a noise-robust score.
2. **REAL force cells:** the robot-side information runs out:
   - 56 of 76 REASSEMBLE misses show only in the operator's next move;
   - HSR drops happen after release, outside the robot's sensors;
   - a wide camera view doesn't resolve them.

   A robot-side post-step check, like the simulation's verify tap, is the missing sensor. **REASSEMBLE doesn't
   record one, so it can't be tested on this data.**
3. **REAL DROID:** proprioception only, about 700 training episodes per lab; 16–37% caught.

Evidence: `experiments/evidence/plateau_v2/` (final_result_v2.json, B0–C4, v0–v3, retry_outcome_v2.json).

# Plateau v3 (2026-12-07): plant metric, per-cell recalibration, ensembles, cameras, sensor gap

Bar: 97–99.9% of failures caught at under 1% of good runs flagged. Guards unchanged: operator-retry leak
control, a fresh seal per final number, the false-alarm and per-type keep rule (v2), counts with every
percentage, simulation labelled.

## Headline: sealed v3, run once (counts first; 95% CIs)

| Lane | Caught (1% point) | Good flagged | Verdict |
|---|---|---|---|
| **SIMULATION** (sealed v3, high noise, cut re-set from 200 good cycles at the cell) | **1,994 / 2,000 (99.7%, 99.45–99.9)**; unseen types 666/666; hardest type, popped, 328/333 | **24 / 8,000 (0.30%)** | **bar met — simulation only** |
| SIMULATION, cut from 1,000 good cycles | 1,997 / 2,000 | 81 / 8,000 (1.01%) | just over |
| **REAL: fresh DROID v3** (AUTOLab, REAL; per-lab recipe, 70/30 scene split) | **9 / 361 (2.5%, 1.1–4.2)** | 0 / 370 | far from the bar |
| same, 5% point | 157 / 361 (43.5%) | 13 / 370 (3.5%) | |

- **Simulation.** Re-setting the cut from good runs at the cell's own noise level fixes v2's failure (v2 flagged
  1,250/8,000 at the same catch). With 50 good cycles the cut is just the highest good score; the count is the same
  here (24 flagged), but that is luck of this draw, not a guarantee.
- **Fresh DROID.** About 350 training episodes per lab, proprioception only. At the 1% point the cut sits at
  the top of ~250 out-of-fold good scores, so almost nothing passes it. WEIRD and RAD had no unused failures
  left and were not in the set.

## Bad parts escaping per 1,000 cycles (real traces; not assuming the two checks are independent)

Measured on the real REASSEMBLE part chains. Takt's retry is the operator's observed next attempt at the same
verb; the second check is the same checker's real flag on that attempt (definition locked before counting).

| REASSEMBLE, B0 checker | 1% point | 5% point |
|---|---|---|
| No checker | 103.4 per 1,000 (474 failures in 4,586 steps) | 103.4 |
| **Escapes after retry + second check** | **27.9 – 46.2 per 1,000** (CI 22.9–33.2 / 40.0–52.8) | 16.6 – 36.9 |
| Counts | 128 (lower) – 212 (upper) escapes; 210 recovered on the retry; 46 held; 84 flagged with no observed retry (counted as escapes only in the upper bound) | |
| False stops | 9.4 per 1,000 | |
| With the kept D2 checker (wrist camera) | 27.5 – 46.0 per 1,000 (126–211 escapes; CI 22.5–32.6 / 39.9–52.4); false stops 8.9 | 14.4 – 35.3 |

- **HSR, 1% point:** D1h missed 103 of 445 trials on the first check (231 per 1,000, 76 of them drops). With the part crop (D4h) it
  misses 100 of 445, so at least **225 per 1,000** escape (74 of the 100 are drops). If every flagged failure's retry also failed unflagged, it would be 733 per 1,000.
  HSR records no retries, so the second check can't be measured. False stops: 1 of 119.
- Even the lower REASSEMBLE bound (27.9 per 1,000) is far above what 97–99.9% catch would give (about 3 to 0.1 per
  1,000).

## Levers (dev only, keep rule v2)

| Round | Change | Result | Kept? |
|---|---|---|---|
| D1 | per-type cuts: REASSEMBLE per verb, HSR per task | REASSEMBLE 345/474 at 50/4,112 (1.2%), worst type −6.6% | no |
| **D1h** | per-task cut, HSR only | HSR known 223/326 at 1/119 (was 215); unseen 177 (was 175) | **yes** |
| D3 | ensembles: REASSEMBLE rank-average of G3 and G3+Chronos; DROID 5-model bag | REASSEMBLE 354/474 at 39/4,112 (B0 351 at 43) but place 5 → 4 of 19; DROID pooled 2,072 vs 1,948 caught, but GuptaLab 56/188 and RPL 12/595 flagged, CLVR 137 → 131 | no |
| sim recal (dev) | SIMULATION: train at low noise, test at mid; cut re-set from N good mid-noise cycles | cut from low: 4,058/4,058 at 479/15,914; **re-set N=200: 4,050 at 40/15,914**; N=1,000: 4,057 at 131; N=50: 4,054 at 442 | yes, became the sealed v3 recipe |
| D2 | REASSEMBLE wrist camera inside the step (frozen DINOv2 at start/50%/90%/end) | 354/474 at 41/4,112 (B0 351 at 43); insert unchanged 148/239; pick 83 → 88; remove 115 → 113; unseen 131. Leak control: not-retried failures 110/132 (B0 109) | **yes, marginal** |
| **D4h** | D1h + head camera cropped around the part after release (frozen DINOv2 + motion) | HSR known 226/326 at **0/119** (D1h 223 at 1/119); drops 48 → 50 of 124; unseen 181 (unseen drops 40 → 41) | **yes** |

Pretrained time-series (Chronos-Bolt) embeddings were tested earlier (A3: +7 REASSEMBLE at 1%) and entered
here only through the D3 ensemble.

## Sensor-gap report: which signal would close the remaining misses

REASSEMBLE, B0, 1% point, 123 misses (`experiments/evidence/plateau_v2/sensor_gap.json`):

| Needs | Misses |
|---|---|
| The part's state after the step (a verify tap or a camera on the part); today only the operator's retry shows it | 99 |
| The state after release (place) | 5 |
| Not separated by any tested signal | 18 |
| Label noise | 1 |

- **Robot-sensor ceiling:** if every miss that needs another sensor stays missed, the most the existing
  REASSEMBLE signals can reach is about 370 of 474 (78%). The bar needs 460 of 474 (97%). **The gap is 90
  failures that the recorded robot signals don't contain.**
- **HSR:** robot→human drops happen after release. A crop on the part from the head camera (D4h) recovers only 2 of 124;
  the head camera rarely sees the drop. It needs a scene camera aimed at the handover zone.
- **REASSEMBLE wrist camera (D2):** inserts stay at 148/239. The wrist view at the step's end doesn't show seating
  depth, so the 99 post-step misses still need a verify tap.
- **DROID:** no force/torque, about 350–700 episodes per lab; it needs a wrist F/T sensor and more data per cell.

## Answer, with counts
- **SIMULATION reaches the bar under seal:** 1,994/2,000 caught at 24/8,000 flagged, including two failure types
  it never saw. The verify tap and the per-cell cut re-set are what get it there.
- **Real data doesn't, and the counts show why:**
  - REASSEMBLE tops out at about 78% from its own sensors (370/474 vs 460 needed);
  - the misses need a post-step check that the dataset doesn't record;
  - HSR drops occur outside the robot's sensing;
  - fresh DROID gives 9/361 at the 1% point.
- No real lane is reported as reaching the bar.

Evidence: `experiments/evidence/plateau_v3/` (final_result_v3.json, D3.json), `experiments/evidence/plateau_v2/`
(sensor_gap.json, B0.json).
