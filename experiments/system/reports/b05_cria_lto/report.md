# Batch b05_cria_lto

gates.py sha256 `8dd08856be7f4b4e5020b734d684b662c63d47c8be3221e476698fc2e74fe85f` · git `1b92f5523e` · 5.7 min · Mon Dec  7 20:31:33 2026

Counts are caught/failures and flagged/good at the **1% point** (cut at 0.9%, conformal on search out-of-fold good scores), with Wilson 95% intervals. Validation is the gate; search is 5-fold GroupKFold out-of-fold. The real-data sealed 20% is held out from this system but earlier project rounds saw those recordings.

## cria_lto

data sha `13d93580bf76fdee` · split sha `453f551a7a58608c` · 72 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `e627e3d81a75f39f` ft · gbm · global

- search: 55/174 caught [0.2516, 0.3885] · 1/126 flagged [0.0014, 0.0436]
- validation: 49/85 caught [0.4704, 0.676] · 0/65 flagged [0.0, 0.0558]
- validation types: insert_plug_3 49/85
- escapes (validation, 1% point): 240.0–566.7 per 1,000 (36–85 of 150); no checker 566.7

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | ft+end · gbm · per_type | `bc0f535eedc73e58` | 111/174 caught [0.5643, 0.7056] · 2/126 flagged [0.0044, 0.056] | 0.9475 | reads_outcome_state |
| 2 | ft+end · bag5 · per_type | `483731b2f45e2238` | 105/174 caught [0.5293, 0.6731] · 3/126 flagged [0.0081, 0.0677] | 0.9478 | reads_outcome_state |
| 3 | ft+contact+end+pose · bag5 · per_type | `0b608aedeb4d62da` | 104/174 caught [0.5235, 0.6677] · 3/126 flagged [0.0081, 0.0677] | 0.9485 | reads_outcome_state |
| 4 | ft+contact+end+pose · gbm · per_type | `6262e49b540eb271` | 101/174 caught [0.5062, 0.6513] · 5/126 flagged [0.0171, 0.0895] | 0.9549 | reads_outcome_state |
| 5 | ft+contact · gbm · per_type | `701ec8a069948c1e` | 99/174 caught [0.4947, 0.6403] · 1/126 flagged [0.0014, 0.0436] | 0.9584 | - |
| 6 | ft+contact · bag5 · per_type | `92c2bfad535e4ce9` | 99/174 caught [0.4947, 0.6403] · 1/126 flagged [0.0014, 0.0436] | 0.9362 | - |
| 7 | ft+contact+end+pose+q · gbm · per_type | `8cf985e54f09e6a7` | 99/174 caught [0.4947, 0.6403] · 5/126 flagged [0.0171, 0.0895] | 0.9499 | reads_outcome_state |
| 8 | ft+contact+end+pose+q · bag5 · per_type | `10cb3f84964e880b` | 95/174 caught [0.4718, 0.6182] · 4/126 flagged [0.0124, 0.0788] | 0.9433 | reads_outcome_state |

### Validated `bc0f535eedc73e58` ft+end · gbm · per_type — FAILS GATES

- validation 1%: 78/85 caught [0.8396, 0.9595] · 0/65 flagged [0.0, 0.0558]; 5%: 82/85 caught [0.9013, 0.9879] · 0/65 flagged [0.0, 0.0558]; AUC 0.9993
- validation types: insert_plug_3 78/85
- escapes after retry + second check (validation, 1% point): 46.7–566.7 per 1,000 (7–85 of 150); no checker 566.7
- shuffled labels: AUC 0.6118, caught 23/174 [0.0897, 0.1905]
- too-good flags: validation catch > search catch + 10 points, shuffled AUC >= 0.55

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/65 flagged, Wilson [0.0, 0.0558] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.8396, 0.9595], fa [0.0, 0.0558] |
| 5_shuffled_label_leak_test | **FAIL** | row-shuffled AUC 0.6118, catch 23/174 Wilson [0.0897, 0.1905] | group-shuffled AUC 0.6397, catch 37/174 Wilson [0.1584, 0.2793] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_below_0.70': True, 'adjacent_group_label_auc': 0.1072} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 78 vs incumbent 49 |

### Validated `483731b2f45e2238` ft+end · bag5 · per_type — FAILS GATES

- validation 1%: 65/85 caught [0.6643, 0.8422] · 0/65 flagged [0.0, 0.0558]; 5%: 79/85 caught [0.8544, 0.9672] · 0/65 flagged [0.0, 0.0558]; AUC 0.9996
- validation types: insert_plug_3 65/85
- escapes after retry + second check (validation, 1% point): 133.3–566.7 per 1,000 (20–85 of 150); no checker 566.7
- shuffled labels: AUC 0.5826, caught 17/174 [0.0619, 0.1509]
- too-good flags: validation catch > search catch + 10 points, shuffled AUC >= 0.55

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/65 flagged, Wilson [0.0, 0.0558] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.6643, 0.8422], fa [0.0, 0.0558] |
| 5_shuffled_label_leak_test | **FAIL** | row-shuffled AUC 0.5826, catch 17/174 Wilson [0.0619, 0.1509] | group-shuffled AUC 0.6632, catch 36/174 Wilson [0.1534, 0.2731] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_below_0.70': True, 'adjacent_group_label_auc': 0.1072} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 65 vs incumbent 49 |

### Validated `0b608aedeb4d62da` ft+contact+end+pose · bag5 · per_type — FAILS GATES

- validation 1%: 68/85 caught [0.7028, 0.8712] · 0/65 flagged [0.0, 0.0558]; 5%: 81/85 caught [0.8852, 0.9816] · 0/65 flagged [0.0, 0.0558]; AUC 0.9993
- validation types: insert_plug_3 68/85
- escapes after retry + second check (validation, 1% point): 113.3–566.7 per 1,000 (17–85 of 150); no checker 566.7
- shuffled labels: AUC 0.6003, caught 16/174 [0.0574, 0.1441]
- too-good flags: validation catch > search catch + 10 points, shuffled AUC >= 0.55

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/65 flagged, Wilson [0.0, 0.0558] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.7028, 0.8712], fa [0.0, 0.0558] |
| 5_shuffled_label_leak_test | **FAIL** | row-shuffled AUC 0.6003, catch 16/174 Wilson [0.0574, 0.1441] | group-shuffled AUC 0.613, catch 38/174 Wilson [0.1634, 0.2855] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_below_0.70': True, 'adjacent_group_label_auc': 0.1072} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 68 vs incumbent 49 |

**Miss triage (search split, best config, 1% point):** 63 misses of 174 failures; learnable from recorded signals 21; needs a missing signal 42. **Ceiling 132/174 (75.9%)**, at the union's cost of 78/126 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- post-step check (verify pull/tap or a part camera); CRIA records the insertion itself only: 42
