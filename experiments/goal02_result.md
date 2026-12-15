# Goal 02 result — a failure checker for Takt, trained and proven on real robot data

2026-12-06. Free Colab (CPU only), $0, no API keys. Data stayed in Drive `MyDrive/takt_goal02`; no dataset files
are in git. Round-by-round log: [JOURNAL.md](JOURNAL.md). Test set definition: [LOCKED_TEST.md](LOCKED_TEST.md).
Evidence: [evidence/](evidence/).

## Headline: catch rate at ≤5% false alarms, two unseen test sets

The final checker (round R9) is gradient-boosted trees over window statistics of force/torque, gripper width,
joint velocity and joint efforts, plus the verb and the action's duration. Its threshold was fixed on training
data only. Each test set was run **once**.

| test set | what is unseen | n (failures / successes) | checker sees | caught | 95% CI | false alarms | AUROC |
|---|---|---|---|---|---|---|---|
| **REASSEMBLE locked test** | 4 parts **and** 37 sessions never used in training or tuning | 261 (40 / 221) | whole action | **26/40 = 65%** | 50–80% | **1/221 = 0.45%** | 0.95 |
| REASSEMBLE locked test | same | same | first half of action | 4/40 = 10% | 2.5–20% | 7/221 = 3.2% | 0.69 |
| **Handover Failure Detection** (test split) | other robots (Toyota HSR, Kinova Gen3), other task (handovers), other sensors | 151 (110 / 41) | whole trial, F/T only | **0/110 = 0%** | 0–0% | 0/41 = 0% | 0.69 |
| Handover | same | same | first half of trial, F/T only | 0/110 = 0% | 0–0% | 0/41 = 0% | 0.53 |

CIs are bootstrap (2,000 resamples) over the failures.

**Reading it honestly**
- On REASSEMBLE the checker generalises to new parts and new sessions: 65% of real failures flagged at the end
  of the action, with 1 false alarm in 221 good actions. Validation on the dev pool had predicted 54% at 5.5%.
  The test did better than validation; with 40 failures the CI is wide (50–80%).
- **Early warning is weak:** at the half-way point it catches only 10%.
- **Flagging at any checkpoint** (25/50/75/100% of the action) catches 30/40 = 75% (62–88%), but at
  18/221 = 8.1% false alarms. That is over the target, so it is not the headline.
- **On a different robot and task the checker fails outright.** No Handover failure crosses the threshold
  learned on REASSEMBLE. Its scores still rank failures somewhat above successes (AUROC 0.69), but the
  scale moves completely (median P(fail) 0.022 on failures vs 0.007 on successes, against a 0.70 cut).
  As a diagnostic only, which uses Handover labels and so is not a valid claim: a cut set on Handover's own
  successes would catch 38% at 4.9%. **A deployment on a new robot needs that robot's own success data to
  set the cut, at minimum.**
- The transfer used the F/T-only version of the recipe, because Handover has no comparable gripper or joint
  channels. That version is weak even on REASSEMBLE (validation 10% at 7.1%). So the Handover result tests
  a weaker checker than the headline one.
- What the data cannot show: failures of an AI policy (REASSEMBLE and Handover are human-teleoperated or
  scripted), failure modes (REASSEMBLE has success/fail only), and what a rollback would have done.

## Per-check cost
| | one check |
|---|---|
| Python (sklearn HistGBM, Colab CPU, one window) | timing not published |
| **C scorer** `qnx/checkers/takt_gbm_checker.c`, gcc -O2, Colab x86-64 | timing not published (R9, 128×16 window; R14, 64×16) |

## How it was built (measure → improve → prove)
1. **Locked test first:** the official REASSEMBLE `test_split1` sessions × 4 parts drawn with a fixed seed
   (medium gear, round peg 3, small gear, square peg 4). 261 segments; sha256 `364cbc9e…ad9460`. Defined before
   any model was trained on the new split. Dev pool = other sessions × other parts (2,882 segments, 299
   failures); the 1,704 cross-term segments are discarded.
2. **15 rounds, one change each**, judged only on dev-pool validation with parts held out (JOURNAL.md):
   logistic F/T 15% → + gripper 41% → + joints 43% → GBM (better ranking, cut drifts to 8% false alarms)
   → cut at 3% inner false alarms 52% → + duration **54% at 5.5%** (R9, final). These did not help: wrist
   camera, per-verb thresholds, end-of-window stats, bias-free F/T, a small 1D-CNN and GRU on raw windows,
   and a 64-step window.
3. **Locked test once, then Handover once**, with nothing retuned.

![metric vs round](evidence/metric_vs_round.png)
![ROC and PR](evidence/roc_pr.png)
![confusion](evidence/confusion_locked_test.png)
![catch time](evidence/catch_time_hist.png)

The catch-time chart uses the any-checkpoint policy: when each test failure is first flagged, as a fraction
of the action and in seconds.

## Caught early (locked test; first flagged at ≤ 50% of the action)
| segment | narration | duration | first flagged | P(fail) at 25 / 50 / 75 / 100% (cuts .27/.34/.42/.81) |
|---|---|---|---|---|
| 2025-01-10-18-23-40/35 | Remove medium gear. | 9.2 s | 25% (2.3 s) | 0.87 / 0.16 / 0.04 / 1.00 |
| 2025-01-10-17-10-38/23 | Insert round peg 3. | 5.2 s | 25% (1.3 s) | 0.30 / 0.12 / 0.60 / 1.00 |
| 2025-01-09-18-34-34/26 | Insert small gear. | 16.3 s | 25% (4.1 s) | 0.65 / 0.22 / 0.00 / 0.88 |
| 2025-01-09-14-11-58/35 | Remove small gear. | 24.2 s | 50% (12.1 s) | 0.01 / 0.53 / 0.21 / 0.99 |
| 2025-01-13-19-29-01/31 | Remove medium gear. | 3.7 s | 50% (1.9 s) | 0.03 / 0.42 / 0.03 / 0.77 |

The 25/50/75% checks are separate models, and their scores are not monotone: an early flag can disappear at
the next checkpoint (e.g. 2025-01-10-17-10-38/23 at 50%). A supervisor that acts on the first flag needs that
behaviour accepted, or the per-checkpoint models made consistent.

## Missed (never flagged) — 10 of 40; two examples
- **2025-01-10-15-34-33/19 "Pick round peg 3."** (9.9 s): P(fail) 0.000 at the end. In F/T, gripper, joints and
  duration this failed pick looks like a successful one. REASSEMBLE gives no failure mode, so I cannot say
  what went wrong. Most likely the failure isn't visible in these channels, and a checker would need the
  camera or a post-action state check.
- **2025-01-09-14-11-58/5 "Remove small gear."** (14.3 s): P(fail) 0.60, below the 0.81 cut. A near miss: the
  cut was set for 3% false alarms on training parts, and a looser cut would catch it at the cost of more
  false alarms.
- **Place** is the weak verb: at the end of the action 0/3 place failures in the test are flagged. Two of them
  are among the 10 misses; the third is flagged only at the 50% checkpoint. Place failures are rare in
  training (22 of 1,089 places in the whole dataset), so the checker has almost nothing to learn from.

## Export for takt-mgr's CHECK step
- **Scorer:** `qnx/checkers/takt_gbm_checker.c`, a takt checker plugin (ABI 1). `init()` loads the trees from a
  `TKGB` file (written by `experiments/goal02/export_gbm.py`); `score()` computes the same statistics from the
  window and returns 1 − P(fail). It fails safe: a bad window or NaN gives 0.
  Config: `-C "model=<file>;verbs=pick,insert,..."` (the verb of each segment index).
- **Window contract:** n_frames × 16 floats. Per frame: F x,y,z | T x,y,z | gripper width | |joint velocity| |
  joint efforts 1–7 | elapsed seconds. The segment is resampled to 128 frames (R9) or 64 (R14).
- **Parity (C vs Python P(fail), all 261 locked-test windows):** R9 max |Δ| = **0**, R14 max |Δ| = **1.5e-10**,
  0 windows over 1e-4. Run with gcc on Colab x86-64. The attempt to repeat it on the host (arm64) hung the
  connector while transferring 1.5 MB, so it was not retried. The scorer compiles cleanly on the host with
  `-Wall -Wextra`.
- **Size:** 300 trees, 18,300 nodes, 532 KB model file. Weights are **not in git** (repo rule); they are in Drive
  `takt_goal02/export/R9.tkgb` and `R14.tkgb`. Verdict mapping: the R9 cut P(fail) > 0.812 equals score
  < 0.188, so set `takt-mgr -W 0.188` to make WORKED = "not flagged", with `-R` below 0.188 (the default `-R 0.20`
  would sit above `-W`). Which flagged scores should count as RECOVERABLE rather than FAILED is not calibrated
  by this data, which has success/fail only.
- **Decision for you:** R9 needs a 128×16 = 2,048-float window, but takt-mgr caps windows at 1,024
  (`TAKT_CHECK_MAX_VALUES`). Either raise the cap to 2,048 (8 KiB per CHECK message) and use R9, or keep the
  cap and use R14 (64×16 = 1,024; −1.7 pt on validation, inside R9's CI; not run on the locked test). I did
  not change takt-mgr.

## Datasets and licences (checked at the official sources)
- **REASSEMBLE**, https://researchdata.tuwien.ac.at/records/0ewrv-8cb44: "Creative Commons Attribution 4.0
  International". DOI 10.48436/0ewrv-8cb44, v1.0.0, published 25 Apr 2025. The README itself names no licence.
  The record notes several recordings with F/T missing for the last action. In the resampled data no segment
  had flat F/T.
- **Handover Failure Detection**, https://zenodo.org/records/10708763: "Creative Commons Attribution 4.0
  International". DOI 10.5281/zenodo.10708763, v1 (2024-02-28). Only the test split (2.2 GB) was streamed once,
  keeping the wrench + timestamps + task_info of 151 trials. Outcomes: 0 success, 1 no approach, 2 no grasp /
  no release, 3 drop.

## Original notebook (REASSEMBLE checker, Colab), full run, unchanged code
4,847 action segments from 149 recordings; 514 real failures. Parts held out (GroupKFold 5); threshold =
95th percentile of success scores on inner training folds.

| action seen | images | catch | 95% CI | false alarms | AUROC |
|---|---|---|---|---|---|
| first 50%  | no  | 0.109 | 0.084–0.136 | 0.059 | 0.644 |
| first 50%  | yes | 0.152 | 0.123–0.183 | 0.061 | 0.651 |
| first 75%  | no  | 0.119 | 0.091–0.150 | 0.063 | 0.665 |
| first 75%  | yes | 0.142 | 0.113–0.173 | 0.080 | 0.635 |
| full       | no  | **0.743** | 0.706–0.780 | **0.097** | 0.930 |
| full       | yes | 0.718 | 0.679–0.759 | 0.096 | 0.930 |

The notebook's own split missed the ≤5% false-alarm target (5.9–9.7% realised). It holds out parts only, not
sessions, and uses the 95th-percentile cut, which drifts on new parts. That drift is why the overnight loop
moved to the 3% inner cut.

## Real file layout (REASSEMBLE, one .h5 per recording)
```
capture_node-camera-image  () |V1233736        (+ timestamps (611,))
events                     (9154240, 3) int64  (event camera)
hama1, hama2               () |V...  video blobs; hama1_audio, hama2_audio int64
hand                       () |V5515440  wrist video blob; hand_audio (739152,) int64; timestamps/hand (2934,)
robot_state/
  compensated_base_force / _torque   (52328, 3)
  gripper_efforts / positions / velocities  (99044, 2)
  joint_efforts / positions / velocities    (99044, 7)
  measured_force / measured_torque   (102088, 3)
  pose (58350, 7), velocity (58334, 6)
segments_info/<i>/{start, end (float64), index, success (bool), text (object)}
segments_info/<i>/low_level/<j>/{start, end, success, text (|S4/|S5)}
timestamps/<one per stream, same length as its data>
```
data.zip: 149 recordings, 58,881,334,586 bytes, read one at a time with HTTP range requests. Official splits:
`train_split1` 111, `test_split1` 37; `2025-01-10-16-17-40` is in neither.

Handover trial folder: `wrench.npy` (N×6), `wrench_ts.npy`, `wrench_resampled.npy`, `joint_*.npy` (13 HSR
joints), `robot_actions.npy`, `human_activity.npy`, `head_cam.mp4`, I3D features, `task_info.json`
(task, robot); labels are `<trial>.json` with `outcome`.

## Part names (17, parsed from the narration; whole dataset)
bnc 295, ethernet 292, bolt 4 292, usb 289, waterproof 281, d sub 281, round peg 3 269, medium gear 266,
large gear 265, square peg 1 261, square peg 4 254, round peg 1 254, small gear 253, round peg 2 253,
square peg 2 250, square peg 3 249, round peg 4 238; plus "no action" 305 (verb "other", 1 failure).
This matches the README's 17 objects. "bolt 4" is taken as parsed.
By verb (segments/failures): insert 1161/244, pick 1195/100, place 1089/22, remove 1097/147, other 305/1.

## Process notes
- Colab cells were kept under ~15 min (feature batches of 12 recordings or 14 min; 22 per batch for two
  batches before you set 12). One early cell ran past the connector's 30-min timeout and dropped the
  connection; after a tab reload the run resumed from Drive.
- The first lock attempt matched 0/37 sessions (a split-name bug). It was redone before any modelling; see
  LOCKED_TEST.md.
- The keep rule had a bug at R1 (it compared false alarms to the previous round, not the target). Fixed and
  logged in JOURNAL.md.
