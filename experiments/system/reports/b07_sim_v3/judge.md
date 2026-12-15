# Judge verdict — b07_sim_v3 (read-only judge subagent; saved verbatim by the builder)

All four SIMULATION incumbents pass every v3 gate on counts I recomputed myself. Nothing I recomputed disagrees with the report.

VERDICT sim:none: PASS 6fc294b05b6183ad — validation 1% point: 932/1514 caught [0.5908,0.6398], 32/3286 flagged = 0.97% (<1%; Wilson upper bound 1.37%). Row null AUC 0.5001, catch-FA 0.0003; group null AUC 0.4981, catch-FA 0.0004 (450 groups). Adjacency 0.6023 is inside 0.30–0.70. Same counts as b02r_sim.
VERDICT sim:tap: PASS 2555c35fd8647420 — 1424/1514 caught [0.9275,0.9514], 23/3286 flagged = 0.70%. Row null AUC 0.5009, catch-FA 0.0006; group null AUC 0.4986, catch-FA 0.0. Same counts as b02r_sim.
VERDICT sim:cam: PASS 6fc294b05b6183ad — same model and same validation counts as sim:none (932/1514, 32/3286), and every gate passes. Same counts as b02r_sim.
VERDICT sim:tapcam: PASS 8cc842684ff83d63 — 1368/1514 caught [0.8877,0.9174], 18/3286 flagged = 0.55%. Row null AUC 0.5021, catch-FA 0.0004; group null AUC 0.5004, catch-FA 0.0002. Same counts as b02r_sim.
No candidate replaces an incumbent. Every non-incumbent fails at least one gate: gate 2 (a type with >= 50 failures drops) everywhere, plus gate 8 (does not beat the incumbent) in sim:none, sim:tap and sim:tapcam, plus gate 1 for 7a89cb1b (34/3286) and 45a43198 (37/3286). The sim:cam camera configs beat 932 but fail gate 2 on heldout:wrong_hole (1 caught by the incumbent, 0 by them).

## Checks
- Counts: rebuilt all 14 val/*.npz files (rows, f1, f5) against y and ftype in runs/system/cache/sim.npz. Caught/n_fail, flagged/n_good, per-type counts and Wilson CIs at both the 1% and 5% points equal the val JSONs, the b07 report.json, and b02r_sim's report.json (1% point, by type) for every config. No mismatch.
- Config set: b07 checks every config b02r_sim validated, except 6fc294b05b6183ad in sim:tap and sim:tapcam (the old baseline there, not the current incumbent); does not affect the verdicts.
- Null blocks: every null_row and null_group has n=50, kind row or group, n_groups=450 (>= 20). All AUC means < 0.55 and all catch-FA means <= 0.02. Each block's text appears verbatim in the matching gate-5 detail in report.json.
- Gates 1 and 4–7 pass for all four incumbents on recomputed counts. Gates 2 and 8 pass only trivially (incumbents scored with no incumbent to compare against); expected for a re-check.
- Hygiene: search (450), validation (240), sealed (240) groups share none. Cache 690 groups, all search or validation, no sealed group. Validation rows = all validation-group rows (4800). Search holds only the 5 training types; heldout:* only in validation.
- Looks: sim:none and sim:cam 3 non-incumbent looks, sim:tap and sim:tapcam 2, each plus 1 incumbent look; within the cap.
- Provenance: data_sha 99cdc2fd… = SHA-256 of sim.npz; gates_sha 53d16347… = gates.py and worktree copy; git e5ab7c9c498b… dirty=False (worktree HEAD); code_sha 789528bbe5db3cdf matches recompute over the worktree code; every result has config_sha and split_sha.
- Too-good flags: none apply (simulation; shuffled AUCs < 0.52; validation catch not above search for any incumbent; sim:tap 100% search vs 94.1% validation).
