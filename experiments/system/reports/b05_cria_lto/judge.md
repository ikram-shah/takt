# Judge verdict — b05_cria_lto (read-only judge subagent; saved verbatim by the builder)

VERDICT cria_lto: FAIL  — no config passes gate 5 on recomputed counts. bc0f535eedc73e58 caught 78/85 at 0/65 flagged, row-shuffled AUC 0.6118 with catch 23/174 (Wilson lower 0.090 > 0.02), group-shuffled 0.6397. 483731b2f45e2238 (65/85) and 0b608aedeb4d62da (68/85) fail the same way. The baseline e627e3d81a75f39f also fails (group-shuffled AUC 0.6598), so it cannot become the first incumbent either.

## Checks
- Counts: recomputed caught/failures/flagged/good, per-type and Wilson intervals at both points for all 4 validation results and the matching search results. All match: incumbent 49/85, 0/65 (83/85, 1/65 at 5%); bc0f 78/85, 0/65; 4837 65/85, 0/65; 0b60 68/85, 0/65; search 55, 111, 105, 104 of 174. No mismatches.
- Hygiene and provenance: search 8 groups, validation 4, sealed 4, no overlap; no insert_typec rows in the cache; cache SHA-256 13d93580… = data_sha; split file SHA 453f551a…; all 76 result files carry config_sha, code_sha, clean commit 1b92f55 and gates_sha 8dd08856… (= gates.py); search folds disjoint; looks 3 + incumbent.
- Gate 6 caveat: adjacent-group AUC 0.107 passes only because the gate is one-sided. Groups are cut exactly where the outcome changes, so neighbours always have the opposite label; the test cannot detect anything here by construction.

The builder's hypothesis: partly supported, not accepted as a whole (shuffled scores not saved; worked from fold makeup, an offsets-only null, and a small logistic regression on 6 F/T columns over 60 shuffles).
- Group-shuffled test: supported. Seed 7 gives fold failure rates 0.44, 0.58, 0.76, 0.00, 0.97. Offsets alone: SD 0.173, 95th pct 0.77, >= 0.60 in 33%. Logistic regression: mean 0.513, SD 0.157, >= 0.60 in 33%; on seed-7 labels 0.644 (0.577 within folds). 0.61–0.66 is consistent with chance; not a leak.
- Row-shuffled test: NOT explained by this mechanism. Fold rates 0.50–0.74; offsets-only null SD 0.044, reaches 0.60 ~0.1%; logistic regression SD 0.048, never reached 0.60 in 60 shuffles; on seed-7 labels 0.560 pooled, 0.519 within folds.
- Open: GBM row-shuffled 0.600 and 0.612 are ~2–2.5 SD out, and all three candidates share one permutation (not independent). Checking within-fold AUC would need retraining.
- Not a label leak in the code: core.oof fits on training folds and scores the held-out fold. The shuffled catch of 9–22% at the 1% point probably comes from whole folds flagged under the cross-fit cut (inference; shuffled FA counts not saved).
- Real-label search AUC is mostly between groups: only fold 1 holds both outcomes; its within-fold AUC 0.97–0.995; its two groups come from different sources.

(a) Validation AUC 0.999 on an unseen task:
- Not duration, source or order: validation AUC 0.620 duration, 0.590 source; by source 1.000 and 0.996; source 1 records failures before successes (rules out a simple drift).
- The label is a measured end state: within each task one end-block column (minimum z over the last 15%) gives AUC 0.965, 0.993, 1.000 for insert_ni, insert_plug_2, insert_plug_3; pose z minimum 0.963–1.000. A plug that does not seat ends higher: the end block measures the outcome rather than predicting it.
- It reads inside the step: not a reads-after-step violation; acceptable as a post-step depth check, but every claim should say it is a depth check, not a prediction.
- The F/T-only baseline also reaches 0.998; one column (std of torque about z) gives 0.957 and 0.97 (inverse). The end block is not the only path.
- Data design caveat: CRIA labels come in contiguous runs per source in all three tasks, so session conditions are fully confounded with the label; this dataset cannot separate them.

(b) "Too good" flags: explained by task difficulty. Search pools insert_ni (31/86) with insert_plug_2 (80/88, 91%); validation insert_plug_3 78/85 (92%), in line with insert_plug_2.

Gate 5 recommendation: change it, don't loosen it. A single-seed AUC cut at 0.60 does not work with 8 single-outcome groups (chance alone fails 33% of honest configs under the group null). Instead: compare the real AUC with a null of >= 50 shuffles and report a p-value; measure within-fold AUC and shuffled catch against the shuffled FA rate; mark the group-level test "not decidable" below ~20 groups (hold, don't pass); make gate 6 two-sided.
