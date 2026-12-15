# Batch t_v3_smoke

gates.py sha256 `53d16347f73f67961c830abf9c3f422dc36678a6789a4c4dba356cd400cb90d6` · git `65dc75e10f` · 0.2 min · Mon Dec  7 20:36:33 2026

Counts are caught/failures and flagged/good at the **1% point** (cut at 0.9%, conformal on search out-of-fold good scores), with Wilson 95% intervals. Validation is the gate; search is 5-fold GroupKFold out-of-fold. The real-data sealed 20% is held out from this system but earlier project rounds saw those recordings.

## ur5fail

data sha `fa528bb896a52284` · split sha `6f1f6bcccea70b1d` · 2 configs · validation looks 1/3 (+ incumbent)

**Incumbent** (batch baseline) `d154942fe5ca09e5` before+subtask · logreg · global

- search: 1/44 caught [0.004, 0.1181] · 3/40 flagged [0.0258, 0.1986]
- validation: 0/10 caught [0.0, 0.2775] · 0/12 flagged [0.0, 0.2425]
- validation types: no_close 0/3, translation_object 0/4, wrong object state or placement 0/3
- escapes (validation, 1% point): 454.5–454.5 per 1,000 (10–10 of 22); no checker 454.5

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | after+subtask · logreg · global | `31322d6f1924c5d2` | 6/44 caught [0.064, 0.2671] · 3/40 flagged [0.0258, 0.1986] | 0.5631 | after_step_image |
| 2 | before+subtask · logreg · global | `d154942fe5ca09e5` | 1/44 caught [0.004, 0.1181] · 3/40 flagged [0.0258, 0.1986] | 0.4244 | - |

### Validated `31322d6f1924c5d2` after+subtask · logreg · global — FAILS GATES

- validation 1%: 0/10 caught [0.0, 0.2775] · 0/12 flagged [0.0, 0.2425]; 5%: 0/10 caught [0.0, 0.2775] · 0/12 flagged [0.0, 0.2425]; AUC 0.6417
- validation types: no_close 0/3, translation_object 0/4, wrong object state or placement 0/3
- escapes after retry + second check (validation, 1% point): 454.5–454.5 per 1,000 (10–10 of 22); no checker 454.5
- shuffled labels: AUC 0.546, caught 4/44 [0.0359, 0.2116]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/12 flagged, Wilson [0.0, 0.2425] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['no progress', 'no_close', 'slip', 'translation_object', 'translation_target', 'wrong object manipulated', 'wrong object state or placement', 'wrong_object'] |
| 4_wilson_cis_present | PASS | catch [0.0, 0.2775], fa [0.0, 0.2425] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4954±0.0683 (within-fold 0.494), catch-FA -0.0046, real AUC p=0.1961 | group null (n=50): AUC 0.5046±0.0832 (within-fold 0.5067), catch-FA 0.0008, real AUC p=0.2157 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.5657} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 0 vs incumbent 0 |

**Miss triage (search split, best config, 1% point):** 38 misses of 44 failures; learnable from recorded signals 0; needs a missing signal 38. **Ceiling 6/44 (13.6%)**, at the union's cost of 4/40 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- instruction-aware after-image check (which object / where it should be), not just image change: 38
