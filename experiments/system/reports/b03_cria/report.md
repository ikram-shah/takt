# Batch b03_cria

gates.py sha256 `4cfb0b417b809dad24d86ec6a1239931aee605027a632e34616bda79c52c7706` · git `37b68abd6c` · 11.3 min · Mon Dec  7 20:15:23 2026

Counts are caught/failures and flagged/good at the **1% point** (cut at 0.9%, conformal on search out-of-fold good scores), with Wilson 95% intervals. Validation is the gate; search is 5-fold GroupKFold out-of-fold. The real-data sealed 20% is held out from this system but earlier project rounds saw those recordings.

## cria

data sha `2a496049ca06bcdd` · split sha `82313c54b447e28d` · 72 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `e627e3d81a75f39f` ft · gbm · global

- search: 133/209 caught [0.5692, 0.6986] · 2/151 flagged [0.0036, 0.047]
- validation: 35/70 caught [0.386, 0.614] · 0/50 flagged [0.0, 0.0714]
- validation types: insert_ni 7/20, insert_plug_3 21/30, insert_typec 7/20
- escapes (validation, 1% point): 291.7–583.3 per 1,000 (35–70 of 120); no checker 583.3

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | ft+contact+end+pose · bag5 · per_type | `0b608aedeb4d62da` | 189/209 caught [0.8568, 0.9372] · 5/151 flagged [0.0142, 0.0752] | 0.9906 | - |
| 2 | ft+contact+end+pose+q · bag5 · per_type | `10cb3f84964e880b` | 189/209 caught [0.8568, 0.9372] · 3/151 flagged [0.0068, 0.0568] | 0.9907 | - |
| 3 | ft+contact · bag5 · per_type | `92c2bfad535e4ce9` | 186/209 caught [0.8403, 0.9255] · 1/151 flagged [0.0012, 0.0366] | 0.9868 | - |
| 4 | ft+contact+end+pose+q · gbm · per_type | `8cf985e54f09e6a7` | 186/209 caught [0.8403, 0.9255] · 4/151 flagged [0.0103, 0.0661] | 0.9923 | - |
| 5 | ft+contact · gbm · per_type | `701ec8a069948c1e` | 185/209 caught [0.8348, 0.9216] · 3/151 flagged [0.0068, 0.0568] | 0.9867 | - |
| 6 | ft+contact+end+pose+q · bag5 · global | `9b0185369615e10e` | 183/209 caught [0.824, 0.9137] · 3/151 flagged [0.0068, 0.0568] | 0.9907 | - |
| 7 | ft+contact+end+pose · gbm · per_type | `6262e49b540eb271` | 180/209 caught [0.8078, 0.9016] · 5/151 flagged [0.0142, 0.0752] | 0.992 | - |
| 8 | ft+contact+end+pose · bag5 · global | `f3b2845311362fef` | 180/209 caught [0.8078, 0.9016] · 5/151 flagged [0.0142, 0.0752] | 0.9906 | - |

### Validated `0b608aedeb4d62da` ft+contact+end+pose · bag5 · per_type — ALL GATES PASS

- validation 1%: 64/70 caught [0.8253, 0.9601] · 0/50 flagged [0.0, 0.0714]; 5%: 66/70 caught [0.8621, 0.9776] · 0/50 flagged [0.0, 0.0714]; AUC 1.0
- validation types: insert_ni 17/20, insert_plug_3 28/30, insert_typec 19/20
- escapes after retry + second check (validation, 1% point): 50.0–583.3 per 1,000 (6–70 of 120); no checker 583.3
- shuffled labels: AUC 0.5023, caught 5/209 [0.0103, 0.0548]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/50 flagged, Wilson [0.0, 0.0714] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['insert_ni', 'insert_plug_3', 'insert_typec'] |
| 4_wilson_cis_present | PASS | catch [0.8253, 0.9601], fa [0.0, 0.0714] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5023, catch 5/209 Wilson [0.0103, 0.0548] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 64 vs incumbent 35 |

### Validated `10cb3f84964e880b` ft+contact+end+pose+q · bag5 · per_type — ALL GATES PASS

- validation 1%: 64/70 caught [0.8253, 0.9601] · 0/50 flagged [0.0, 0.0714]; 5%: 65/70 caught [0.8434, 0.9691] · 0/50 flagged [0.0, 0.0714]; AUC 1.0
- validation types: insert_ni 17/20, insert_plug_3 28/30, insert_typec 19/20
- escapes after retry + second check (validation, 1% point): 50.0–583.3 per 1,000 (6–70 of 120); no checker 583.3
- shuffled labels: AUC 0.5103, caught 2/209 [0.0026, 0.0342]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/50 flagged, Wilson [0.0, 0.0714] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['insert_ni', 'insert_plug_3', 'insert_typec'] |
| 4_wilson_cis_present | PASS | catch [0.8253, 0.9601], fa [0.0, 0.0714] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5103, catch 2/209 Wilson [0.0026, 0.0342] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 64 vs incumbent 35 |

### Validated `92c2bfad535e4ce9` ft+contact · bag5 · per_type — ALL GATES PASS

- validation 1%: 61/70 caught [0.7734, 0.9309] · 0/50 flagged [0.0, 0.0714]; 5%: 64/70 caught [0.8253, 0.9601] · 0/50 flagged [0.0, 0.0714]; AUC 0.9983
- validation types: insert_ni 15/20, insert_plug_3 28/30, insert_typec 18/20
- escapes after retry + second check (validation, 1% point): 75.0–583.3 per 1,000 (9–70 of 120); no checker 583.3
- shuffled labels: AUC 0.4763, caught 1/209 [0.0008, 0.0266]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/50 flagged, Wilson [0.0, 0.0714] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['insert_ni', 'insert_plug_3', 'insert_typec'] |
| 4_wilson_cis_present | PASS | catch [0.7734, 0.9309], fa [0.0, 0.0714] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4763, catch 1/209 Wilson [0.0008, 0.0266] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 61 vs incumbent 35 |

**Miss triage (search split, best config, 1% point):** 20 misses of 209 failures; learnable from recorded signals 18; needs a missing signal 2. **Ceiling 207/209 (99.0%)** — learnable = caught out-of-fold at the 1% point by some config in this batch (union: an upper bound).

- post-step check (verify pull/tap or a part camera); CRIA records the insertion itself only: 2
