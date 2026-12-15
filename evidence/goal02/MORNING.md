# Checker results: the experiment system, 7–8 Dec 2026

Summary of the checker experiments run on 7–8 Dec 2026. Every evaluation was closed and judged.

## The short answer
- **Real data does not reach 97–99.9% caught at under 1% false alarms. The system shows why with counts.**
  - On every real dataset, the misses that need a signal the data never recorded outnumber the misses a better model could still find.
  - The best real checkers that the judge accepted catch **18–62%** of failures on the sealed sets, at 0–1 good runs flagged.
- **In SIMULATION, a verify tap after each step reaches 95% caught at 0.68% false alarms on a fresh sealed set.** That includes **90% of failure types the checker never trained on**.
  - The simulator does **not** transfer to real data: a checker trained in simulation scores AUC 0.41 on real inserts, worse than chance.
  - So the simulation result is an argument for adding the sensor. It is not a performance claim on real data.

## Verdicts (read-only judge; nothing kept without a judge PASS)
| Batch | What | Verdict |
|---|---|---|
| b01r → b06_real_v3 | Real data: REASSEMBLE, HSR, DROID labs | **PASS** for HSR, DROID CLVR/RAIL/RPL/TRI (re-confirmed under gates v3). REASSEMBLE **FAIL**: nothing passes. IRIS excluded (collector confound). PennPAL FAIL (3 failures). |
| b02r_sim → b07_sim_v3 | SIMULATION sensor lab | **PASS** for all 4 sensor incumbents under v3. |
| sealed SIMULATION (fresh set) | One-shot runs | **ACCEPT**. A first attempt leaked held-out types through validation; the judge confirmed the fix before the rerun. |
| b03_cria | CRIA, split by 10-episode blocks | **FAIL**: the split leaked collection blocks; the judge caught it. |
| b05_cria_lto | CRIA, leave-task-out | **FAIL** on gate 5. The strong signal is a depth reading, and labels are confounded with collection blocks. |
| b09_droid_capacity | Deeper GBM / logistic regression, DROID labs | Incumbents stand (judge PASS); no candidate passes. TRI deeper GBM 81/314 but 2/175 flagged. DROID search is exhausted with the recorded signals. |
| HSR placement (Thoduka et al. 2021) | Real HSR placing a book, camera after release | **Judge: ACCEPT-AS-DESCRIPTIVE, not gated**: all 60 failures sit in one collection block. Learned 'normal' from 54 successes outside it; caught 1–4/60 at 0/7 same-block successes flagged (robot sensors AUC 0.43, head-camera embedding 0.64, depth change 0.45). Drops 0–1/23. |
| b10_sim_cam | SIMULATION: camera models aimed at wrong_hole | Incumbents stand (judge PASS). Camera GBMs catch 0/147 wrong_hole; camera logistic regression 81/147 but flags 37/3,286 (1.13%) and drops other types. A camera that sees lateral offset still needs a model built to extrapolate. |
| b04_ur5fail | UR5-Fail, before and after images | **FAIL**: an after-step image check does not close the gap here. |
| b08_bag | Bagged / deeper models, REASSEMBLE and HSR | **Stopped after search**: nothing beat the existing best on search (REASSEMBLE 187 vs 190/192; HSR 136 vs 137), so no validation looks were spent. |

## Best honest counts (1% point; Wilson 95% CIs)

**REAL, sealed, run once with judge authorisation.** These sets are held out from this system, but earlier project rounds saw the recordings:

| dataset | caught | good flagged | note |
|---|---|---|---|
| HSR (Toyota handover) | **40/65** (62%, 49–72%) | 1/24 (4.2%, CI 0.7–20%) | only 24 good runs, so one false alarm is over 1% |
| DROID RAIL | **133/457** (29%, 25–33%) | 0/251 | in-distribution by date |
| DROID TRI | **60/331** (18%, 14–23%) | 1/240 (0.4%) | in-distribution by date |
| DROID CLVR | 15/42 (36%, 23–51%) | 0/47 | small |
| DROID RPL | 6/17 (35%, 17–59%) | 0/27 | small |
| REASSEMBLE | — | — | No config passes the frozen gates. The best validation result is 65/82 at 5/814, but it loses catches on a large type. The baseline flags 1.11%. |

**SIMULATION (labelled), fresh sealed set, run once:** 2,400 failures, half of them held-out types; 6,000 good.

| sensors | caught | good flagged | seen types | unseen types |
|---|---|---|---|---|
| robot only | 1,522 (63%) | 52 (0.87%) | 944/1,200 | 578/1,200 |
| **+ verify tap** | **2,279 (95.0%)** | **41 (0.68%)** | 1,200/1,200 | 1,079/1,200 |
| + tap + camera | 2,198 (91.6%) | 6 (0.10%) | 1,199/1,200 | 999/1,200 |

The miss left over is `wrong_hole`, a part fully seated in the neighbouring hole. The tap cannot feel it, and the camera model does not extrapolate to it.

## Why real data stops short (`reports/miss_analysis.md`, search split, 1% point)
| dataset | misses of best config | learnable from what's recorded | needs a signal not recorded |
|---|---|---|---|
| REASSEMBLE | 81 of 273 | 31 (catching them all costs 197/2,439 false alarms) | **50**: 37 need the part state after the step, 12 unknown, 1 place |
| HSR | 59 of 196 | 21 | **38**: a scene camera for drops after release; finger contact |
| DROID RAIL / TRI / CLVR / RPL | 1,088 / 851 / 208 / 388 | 113 / 43 / 23 / 61 | **975 / 808 / 185 / 327**: wrist force/torque or a task-aware camera |
| CRIA (leave-task-out) | 63 of 174 | 21 | **42**: a post-step check |

The best mix of configs that stays under 1% false alarms adds little: REASSEMBLE goes from 192 to 197 on search.

## What failed and why (all caught before anything was kept)
1. **Provenance gaps.** The first runs were recorded on a dirty tree. Every result now carries a code hash, and batches run from frozen git worktrees.
2. **Sealed SIMULATION leak.** The held-out types were trained on through the validation split. The fix was judge-reviewed and the run repeated on a fresh set.
3. **CRIA collection-block leak.** Each outcome is recorded in a long run of 30–50 episodes. The fixes are leave-task-out, an adjacent-group test (it scores the leaky split 0.92) and gates v3 with 50-shuffle nulls.
4. **CRIA's 78/85 on an unseen task is a depth check.** The plug's final height reads the outcome directly. It is a real and useful signal, but the dataset can't separate it from the collection block.
5. **HSR placement:** the release puts all 60 failures in trials 48–114, between two blocks of successes (confounded with collection block by construction). A generic after-release camera check — whole-frame embedding or a fixed-window depth change — catches almost none (falls 0–1 of 23). A post-release check would need the object located in the image, not a whole-frame signal.
6. **UR5-Fail:** a generic after-step image embedding catches 0/10 in validation (AUC 0.64 vs 0.52 without it). A task-aware image check would be needed.

## Which numbers can be quoted
**Use (with the labels shown):**
- Real numbers, each with its count: HSR sealed 40/65 at 1/24; RAIL 133/457 at 0/251; TRI 60/331 at 1/240.
  - Say "held out from this system; seen by earlier project rounds".
  - Say "1% false-alarm point".
  - For HSR, say "one false alarm in 24".
- The plant-level result, only with its caveat: the plateau v3 analysis found REASSEMBLE escapes fall from 103.4 to 27.9–46.2 per 1,000 steps with the checker and the observed retry (dev data). No REASSEMBLE config passes this system's frozen gates, so label it "dev analysis, not gate-approved", or leave it out.
- The SIMULATION sensor case, labelled SIMULATION every time:
  - a verify tap takes the checker from 63% to 95% at under 1% false alarms;
  - it catches 90% of failure types never seen in training;
  - simulation does not transfer to real data (AUC 0.41).
- The miss analysis as the honest headline: "most real misses need a signal the robot never recorded; the verify tap is the signal to add."

**Do not use:**
- any HSR placement number as detection performance (descriptive; confounded with collection block; 7 same-block successes);
- the CRIA 64/70 or 78/85, or any CRIA number, as detection performance;
- the first, leaky sealed SIMULATION numbers;
- REASSEMBLE validation 65/82, which fails the gates;
- the IRIS numbers;
- any claim of 97% or more on real data.

## Untried ideas, in order
  1. HSR placement: an object-located post-release check (find the book in the head camera, track its depth) — a new method, to be pre-registered before touching the test block again.
  2. CERTH SnapFit force profiles (3.4 MB).
  3. Per-verb REASSEMBLE models.
