# Catch-rate probes: which unused REASSEMBLE signal catches the r2 checker's misses? (DEV only)

**Winner: the change in gripper position during the 1 s after a step**, as a non-learned layer next to r2. On the
full dev pool, under the goal06 loop's protocol (part-grouped CV, chain-level cut):

| job false-alarm target | r2 (L) caught · good chains flagged | **r2 + P** caught · good chains flagged |
|---|---|---|
| 1% | 175/299 · 8/1133 | **194/299** · 11/1133 |
| 3% | 196/299 · 28/1133 | **214/299** · 19/1133 |
| 5% | 207/299 · 61/1133 | **221/299 · 42/1133** |
| 10% | 223/299 · 149/1133 | **231/299** · 106/1133 |

At 5%: catch **+4.6 pts [95% CI +0.7, +8.7]** and good-chain false alarms **−1.7 pts [−2.9, −0.4]** (paired bootstrap
by chain, 2,000 resamples). First-step failures 84 → 90 of 102. **Place failures stay weak: 0 → 1 of 11.**
These are dev numbers. The exam (EXAM.md) wasn't touched, and the loop's own acceptance rules (quiz, bar) still
apply.

## Exam safety
Recordings of the official test sessions were never opened: no sequences, no metadata, no raw downloads. The exam's
REASSEMBLE ids all lie in those sessions. Dev = other sessions × other parts. The script asserts 2,882 segments and
299 failures, and that no dev id is in EXAM.md. The dev-only reimplementation of r2 reproduces the loop exactly:
207/299 at 61/1133.

## Probes (fail-fast; kill rule: no lift on the misses at the same false-alarm level within 20 min)
Probe set: r2's dev misses, plus good runs of the same verbs from all-good chains, in the 22 recordings holding
the most place and first-step misses (42 of 92 misses; 10/11 place, 16/18 first-in-chain). HistGBM, GroupKFold by
part, cut at 5% FA on out-of-fold goods. Reference = r2's own inputs trained the same way: **11/42**. Shuffled-label
null 5%.

| family (unused by r2) | result | decision |
|---|---|---|
| full-rate F/T (1 kHz transients, residual energy, spikes) | 2/28 at 11 rec (base 4), AUROC 0.61 | killed at 12 min |
| audio (hand + scene mics, MP3: level, peak, centroid, onsets) | 5/28 but AUROC 0.51 (chance ranking) | killed at 12 min |
| video (wrist camera motion energy) | 3/28 (base 4), AUROC 0.58 | killed at 12 min |
| pose / Cartesian velocity / compensated base force | +base 11/42 = base, AUROC 0.79 | killed at 21 min |
| gripper effort / velocity | **all zeros in REASSEMBLE** (not recorded) | killed |
| gripper position in-step | already in r2 (+base = base) | killed |
| **gripper position change, 1 s after the step** | 21/42 alone (place 7/10, first-step 10/16) at 3.3% FA | **kept → full-dev test above** |

The killed families' numbers at 22 recordings (reported after the kill decision, for transparency only): F/T
1/42, audio 1/42, video 3/42 alone.

## Caveats
- The P layer looks 1 s past the end of the step, so the check comes 1 s later than r2's. That's the same post
  window goal05's O layer uses.
- It's close to r3's end-state idea, which was reverted because its learned cut drifted on new parts. P differs:
  one feature, the post-step *change* rather than the mean, scored by a robust z per verb with no model. On dev
  its realised job false alarms stayed under target (42/1133 at 5%), but the loop's quiz and bar should decide.
- The probe subset is small (42 misses), so the probe-stage numbers are screening only. The full-dev test is the
  evidence.

## Hand-off (for the checker loop)
- `p_layer.py`: drop-in `p_score(fit_rows, rows, PO, PV, Y, VERB)`, using the v2 post window that layers.py
  already loads. The module was checked against the evaluated layer (max |Δ| 0.001, float32 rounding).
- `r6_proposal.json`: round config (`layers: [L, P]`, model unchanged).
- `post_grip_change_dev.csv`: the feature for all 2,882 dev segments (2,763 with a valid post window).

## Files
`probe_lib.py` (dev loader + r2), `baseline_misses.py`, `extract_probe.py` + `av_feats.py` (raw streaming, deleted
after), `probe_eval.py`, `grip_ablate.py`, `grip_post_split.py`, `full_dev_eval.py`, `boot_gain.py`. Outputs are in
`runs/probes/` (git-ignored).
