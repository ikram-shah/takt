# Judge verdict — sealed SIMULATION results on sim_fresh (read-only judge subagent; saved verbatim by the builder)

VERDICT sealed-sim: ACCEPT — none 1522/2400 (seen 944/1200, heldout 578/1200) at 52/6000; tap 2279/2400 (1200/1200, 1079/1200) at 41/6000; tapcam 2198/2400 (1199/1200, 999/1200) at 6/6000. All at the 1% point; SIMULATION only.

## Checks
1. sim_fresh.npz sha256 = 55e10151…, matches SEALED_MANIFEST.json (8400 rows / 2400 failures) and the sealed_sha in all three results; old sim.npz hash still matches. Cache vs fresh: 0 shared rowids, 0 shared groups; old sealed vs fresh: 0 shared groups. Recounted 5 seen types × 240 and 6 held-out types × 200 failures plus 6000 successes.
2. config_shas (6fc294b0, 2555c35f, 8cc84268) equal incumbent.json and the approvals b02r_sim__sim_{none,tap,tapcam}__<sha>.json; git diff 37b68ab HEAD shows no change to incumbent.json, core.py, sealed_run.py or the approvals; run used fixed code (37b68ab); dirty flag fits uncommitted report files.
3. heldout_rows_excluded = 910 = the cache's heldout:* failure count; trained_rows 12890 = 13800 − 910; sealed_run.py filters every array and block before the out-of-fold fit and the final fit.
4. Each sim_*__sim_fresh.DONE exists once with the matching sha (20:15:48 / 20:15:58 / 20:16:01), after judge_sealed_fix.md (20:15:46) and before each report; written before scoring, blocks a second run.
5. By-type counts add up; seen plus held-out = 1200 + 1200; n_good = 6000; Wilson CIs recompute (z = 1.96). Seen vs held-out at 1%: none 944/1200 [0.763, 0.809] and 578/1200 [0.454, 0.510]; tap 1200/1200 [0.997, 1] and 1079/1200 [0.881, 0.915]; tapcam 1199/1200 [0.995, 1.0] and 999/1200 [0.810, 0.853].
6. Consistent with b02r validation: catch none 63.4% vs 61.6%; tap 95.0% vs 94.1%; tapcam 91.6% vs 90.4%. wrong_hole none 2/200, tap 96/200 (validation 68/147), tapcam 0/200 (validation 1/147). No repeat of the leaky pattern (141–153/153).
7. Notes, not blocking: sim:none FA CI upper 1.13% (point 0.87%). tapcam's 1% and 5% points identical (6/6000): its fresh-set good scores sit well below the out-of-fold reference, so its nominal FA rates are conservative. Incumbents chosen partly on held-out-type validation counts (selection, not training). All SIMULATION; not evidence about real data.
