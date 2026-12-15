# Judge verdict — b10_sim_cam (read-only judge subagent; saved verbatim by the builder)

VERDICT sim:cam: PASS 6fc294b05b6183ad — incumbent stands (932/1514 caught, 32/3286 flagged, wrong_hole 1/147). No candidate passes: gbm_deep ee24232c 1256/1514, 23/3286 and gbm_deep 81f03de3 1260/1514, 29/3286 both drop wrong_hole from 1 to 0 of 147 (gate 2). logreg 45a43198 catches 1319/1514 but flags 37/3286 (1.13%, gate 1) and drops key_rotated 165→153, misaligned 138→137 and search jammed 366→362 (gate 2), even though it catches 81/147 wrong_hole.
VERDICT sim:tapcam: PASS 8cc842684ff83d63 — incumbent stands (1368/1514 caught, 18/3286 flagged, wrong_hole 1/147). gbm_deep 1f07176d: 1367/1514, wrong_hole 1→0 (gates 2 and 8). gbm_deep 53cfb248: 1366/1514, foreign_object 133→132 and wrong_hole 1→0 (gates 2 and 8). gbm_deep d0417a9c: 1368/1514 only ties, and gate 8 needs strictly more (gate 8).

## Checks
- Counts: recomputed every val npz (rows, f1) against runs/system/cache/sim.npz using core.counts. Overall and per-type counts, incl. heldout:wrong_hole, match each val JSON and the report exactly. No mismatch.
- Incumbents vs b07_sim_v3: for both incumbents (6fc294b0 on sim:cam, 8cc84268 on sim:tapcam) the val counts and row arrays are identical to runs/system/batches/b07_sim_v3/val.
- Gates: re-ran gates.evaluate (v3) on recomputed val and search counts with the shuffle/null values from each JSON; failing gates match the report exactly. Row and group nulls 0.499–0.501, shuffled AUCs 0.495–0.513: gate 5 passes for every candidate. No too-good flags: validation catch below search catch in every case.
- Caveat: no logreg candidate was validated for sim:tapcam, only three gbm_deep runs.
- Split hygiene: no group in both val and search rows for either dataset; no heldout:* types in search rows; "no sealed group in the cache" taken from the report's hygiene flags (not checked independently).
- Provenance: data_sha 99cdc2fd… = sha256 of sim.npz; split_sha bffa498a…; gates_sha 53d16347… = gates.py and the frozen worktree; code_sha 789528bbe5db3cdf = runs/system/wt/ab883ae135a7; git ab883ae1 exists, dirty=False, worktree clean under experiments/system.
- Looks: exactly 3 non-incumbent looks plus 1 incumbent look per dataset in b10_sim_cam.
- Working tree: the main checkout has an uncommitted change to experiments/system/incumbent.json (droid:* entries updated from b06 to b09_droid_capacity; sim:cam and sim:tapcam untouched); doesn't affect this verdict but should be committed.
