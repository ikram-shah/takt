# Judge verdict — b09_droid_capacity (read-only judge subagent; saved verbatim by the builder)

No candidate passes in b09_droid_capacity, so all four incumbents stay. Every count I recomputed matches the report, and I found nothing suspicious that lacks an explanation.

VERDICT droid:CLVR: PASS 2d637e13c274a004  — incumbent 53/113 caught, 1/118 flagged (same as b06); gbm_deep 44/113 with 3/118 flagged fails gates 1, 2 and 8; logreg 6/113 fails gates 2 and 8.
VERDICT droid:RAIL: PASS 2d637e13c274a004  — incumbent 260/769, 0/186 (same as b06); gbm_deep 255/769 fails gate 2 (type "none" drops 260->255) and gate 8; logreg 181/769 fails gates 2 and 8.
VERDICT droid:RPL: PASS d437c7b616d2534c  — incumbent 7/40, 0/75 (same as b06); gbm_deep 4/40, 0/75 fails gate 8 and fails gate 2 on search (validation has only 40 failures, under the 50 that gate 2 needs).
VERDICT droid:TRI: PASS 2d637e13c274a004  — incumbent 74/314, 0/175 (same as b06); gbm_deep 81/314 but 2/175 flagged = 1.14%, which fails gate 1, and fails gate 2 on search; logreg 15/314 fails gates 2 and 8.

## Checks
- Counts: recomputed caught/failures, flagged/good and per-type counts from val/*.npz (rows, f1) and the cache labels for all 11 validation results; all equal the result .json files; all Wilson 95% intervals match. The only failure type is "none".
- Incumbents vs b06: each incumbent's counts are identical between b09 and runs/system/batches/b06_real_v3/val; the b06 judge passed all four.
- Gates: on my counts, gate 1 and gate 8 agree with the report. The search-side gate 2 failures for RPL and TRI gbm_deep were taken from report.json without recomputing the search split.
- Provenance: gates.py hashes to 53d16347…, matching the report and every result; every data hash equals the SHA-256 of its runs/system/cache/droid_<ds>.npz; all results share code hash 789528bbe5db3cdf and git commit 8411cce68a (clean; exists). Split hashes present.
- Split hygiene: search, validation and sealed groups don't overlap in any of the four split files; no sealed group in any cache.
- Looks: 2 non-incumbent looks each for CLVR, RAIL and TRI, 1 for RPL; within the limit of 3.
- Too-good flags: only CLVR gbm_deep (validation catch > search + 10 points); it fails anyway, and the incumbent carries the same pattern (explained by the b06 judge). No real-data catch reaches 97%. Report-quoted shuffled-label AUCs < 0.55 (shuffles not rerun).
- Mismatches: none.
