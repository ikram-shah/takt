# Batch b09_droid_capacity

gates.py sha256 `53d16347f73f67961c830abf9c3f422dc36678a6789a4c4dba356cd400cb90d6` · git `8411cce68a` · 121.5 min · Tue Dec  8 08:28:43 2026

Counts are caught/failures and flagged/good at the **1% point** (cut at 0.9%, conformal on search out-of-fold good scores), with Wilson 95% intervals. Validation is the gate; search is 5-fold GroupKFold out-of-fold. The real-data sealed 20% is held out from this system but earlier project rounds saw those recordings.

## droid:CLVR

data sha `2db3e853fe8fa6d8` · split sha `4f1be614773fd9c7` · 3 configs · validation looks 2/3 (+ incumbent)

**Incumbent** (judge-approved) `2d637e13c274a004` x · bag5 · global

- search: 70/278 caught [0.2044, 0.306] · 1/268 flagged [0.0007, 0.0208]
- validation: 53/113 caught [0.3796, 0.5605] · 1/118 flagged [0.0015, 0.0464]
- validation types: none 53/113
- escapes (validation, 1% point): 259.7–489.2 per 1,000 (60–113 of 231); no checker 489.2

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | x · gbm_deep · global | `07a173f4ba400021` | 73/278 caught [0.2143, 0.3173] · 1/268 flagged [0.0007, 0.0208] | 0.8675 | - |
| 2 | x · bag5 · global | `2d637e13c274a004` | 70/278 caught [0.2044, 0.306] · 1/268 flagged [0.0007, 0.0208] | 0.863 | - |
| 3 | x · logreg · global | `d437c7b616d2534c` | 18/278 caught [0.0413, 0.1] · 1/268 flagged [0.0007, 0.0208] | 0.7806 | - |

### Validated `07a173f4ba400021` x · gbm_deep · global — FAILS GATES

- validation 1%: 44/113 caught [0.3045, 0.4815] · 3/118 flagged [0.0087, 0.0721]; 5%: 80/113 caught [0.6184, 0.7839] · 10/118 flagged [0.0467, 0.149]; AUC 0.9067
- validation types: none 44/113
- escapes after retry + second check (validation, 1% point): 298.7–489.2 per 1,000 (69–113 of 231); no checker 489.2
- shuffled labels: AUC 0.4791, caught 0/278 [0.0, 0.0136]
- too-good flags: validation catch > search catch + 10 points

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | **FAIL** | 3/118 flagged, Wilson [0.0087, 0.0721] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 53->44/113 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.3045, 0.4815], fa [0.0087, 0.0721] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4975±0.0334 (within-fold 0.499), catch-FA 0.0004, real AUC p=0.0196 | group null (n=50): AUC 0.4716±0.0448 (within-fold 0.4967), catch-FA -0.0023, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.4091} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 44 vs incumbent 53 |

### Validated `d437c7b616d2534c` x · logreg · global — FAILS GATES

- validation 1%: 6/113 caught [0.0246, 0.111] · 0/118 flagged [0.0, 0.0315]; 5%: 38/113 caught [0.2558, 0.4275] · 3/118 flagged [0.0087, 0.0721]; AUC 0.8855
- validation types: none 6/113
- escapes after retry + second check (validation, 1% point): 463.2–489.2 per 1,000 (107–113 of 231); no checker 489.2
- shuffled labels: AUC 0.4845, caught 1/278 [0.0006, 0.0201]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/118 flagged, Wilson [0.0, 0.0315] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 53->6/113; search:none 70->18/278 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.0246, 0.111], fa [0.0, 0.0315] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.5036±0.0341 (within-fold 0.5042), catch-FA -0.0006, real AUC p=0.0196 | group null (n=50): AUC 0.4886±0.0505 (within-fold 0.4969), catch-FA -0.0004, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.4091} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 6 vs incumbent 53 |

**Miss triage (search split, best config, 1% point):** 205 misses of 278 failures; learnable from recorded signals 15; needs a missing signal 190. **Ceiling 88/278 (31.6%)**, at the union's cost of 2/268 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 190

## droid:RAIL

data sha `5abad3c04088c7e7` · split sha `f58e4725c3fe92b5` · 3 configs · validation looks 2/3 (+ incumbent)

**Incumbent** (judge-approved) `2d637e13c274a004` x · bag5 · global

- search: 645/1733 caught [0.3497, 0.3952] · 5/565 flagged [0.0038, 0.0205]
- validation: 260/769 caught [0.3055, 0.3723] · 0/186 flagged [0.0, 0.0202]
- validation types: none 260/769
- escapes (validation, 1% point): 533.0–805.2 per 1,000 (509–769 of 955); no checker 805.2

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | x · bag5 · global | `2d637e13c274a004` | 645/1733 caught [0.3497, 0.3952] · 5/565 flagged [0.0038, 0.0205] | 0.875 | - |
| 2 | x · gbm_deep · global | `07a173f4ba400021` | 441/1733 caught [0.2345, 0.2755] · 6/565 flagged [0.0049, 0.023] | 0.8729 | - |
| 3 | x · logreg · global | `d437c7b616d2534c` | 380/1733 caught [0.2004, 0.2394] · 5/565 flagged [0.0038, 0.0205] | 0.8376 | - |

### Validated `07a173f4ba400021` x · gbm_deep · global — FAILS GATES

- validation 1%: 255/769 caught [0.2992, 0.3656] · 0/186 flagged [0.0, 0.0202]; 5%: 440/769 caught [0.5369, 0.6067] · 4/186 flagged [0.0084, 0.054]; AUC 0.9038
- validation types: none 255/769
- escapes after retry + second check (validation, 1% point): 538.2–805.2 per 1,000 (514–769 of 955); no checker 805.2
- shuffled labels: AUC 0.511, caught 15/1733 [0.0053, 0.0142]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/186 flagged, Wilson [0.0, 0.0202] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 260->255/769; search:none 645->441/1733 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.2992, 0.3656], fa [0.0, 0.0202] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4962±0.0179 (within-fold 0.4975), catch-FA -0.0007, real AUC p=0.0196 | group null (n=50): AUC 0.4916±0.024 (within-fold 0.5016), catch-FA -0.0023, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.5046} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 255 vs incumbent 260 |

### Validated `d437c7b616d2534c` x · logreg · global — FAILS GATES

- validation 1%: 181/769 caught [0.2067, 0.2666] · 0/186 flagged [0.0, 0.0202]; 5%: 338/769 caught [0.4048, 0.4748] · 2/186 flagged [0.003, 0.0384]; AUC 0.8696
- validation types: none 181/769
- escapes after retry + second check (validation, 1% point): 615.7–805.2 per 1,000 (588–769 of 955); no checker 805.2
- shuffled labels: AUC 0.4932, caught 13/1733 [0.0044, 0.0128]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/186 flagged, Wilson [0.0, 0.0202] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 260->181/769; search:none 645->380/1733 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.2067, 0.2666], fa [0.0, 0.0202] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4994±0.0156 (within-fold 0.5004), catch-FA -0.0002, real AUC p=0.0196 | group null (n=50): AUC 0.4997±0.0281 (within-fold 0.5012), catch-FA -0.0018, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.5046} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 181 vs incumbent 260 |

**Miss triage (search split, best config, 1% point):** 1088 misses of 1733 failures; learnable from recorded signals 98; needs a missing signal 990. **Ceiling 743/1733 (42.9%)**, at the union's cost of 9/565 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 990

## droid:RPL

data sha `cf058dc89b094970` · split sha `b115b11416af4084` · 2 configs · validation looks 1/3 (+ incumbent)

**Incumbent** (judge-approved) `d437c7b616d2534c` x · logreg · global

- search: 136/524 caught [0.2239, 0.2987] · 4/493 flagged [0.0032, 0.0207]
- validation: 7/40 caught [0.0875, 0.3195] · 0/75 flagged [0.0, 0.0487]
- validation types: none 7/40
- escapes (validation, 1% point): 287.0–347.8 per 1,000 (33–40 of 115); no checker 347.8

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | x · logreg · global | `d437c7b616d2534c` | 136/524 caught [0.2239, 0.2987] · 4/493 flagged [0.0032, 0.0207] | 0.855 | - |
| 2 | x · gbm_deep · global | `07a173f4ba400021` | 65/524 caught [0.0985, 0.155] · 4/493 flagged [0.0032, 0.0207] | 0.8598 | - |

### Validated `07a173f4ba400021` x · gbm_deep · global — FAILS GATES

- validation 1%: 4/40 caught [0.0396, 0.2305] · 0/75 flagged [0.0, 0.0487]; 5%: 19/40 caught [0.3294, 0.625] · 0/75 flagged [0.0, 0.0487]; AUC 0.9233
- validation types: none 4/40
- escapes after retry + second check (validation, 1% point): 313.0–347.8 per 1,000 (36–40 of 115); no checker 347.8
- shuffled labels: AUC 0.5124, caught 0/524 [0.0, 0.0073]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/75 flagged, Wilson [0.0, 0.0487] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | search:none 136->65/524 |
| 3_small_types_not_decided | PASS | reported only: ['none'] |
| 4_wilson_cis_present | PASS | catch [0.0396, 0.2305], fa [0.0, 0.0487] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4927±0.0218 (within-fold 0.4938), catch-FA -0.0014, real AUC p=0.0196 | group null (n=50): AUC 0.4426±0.0713 (within-fold 0.4795), catch-FA -0.0057, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.5337} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 4 vs incumbent 7 |

**Miss triage (search split, best config, 1% point):** 388 misses of 524 failures; learnable from recorded signals 20; needs a missing signal 368. **Ceiling 156/524 (29.8%)**, at the union's cost of 8/493 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 368

## droid:TRI

data sha `67ffab40ad1889e7` · split sha `76c5d9a4d77bbf7b` · 3 configs · validation looks 2/3 (+ incumbent)

**Incumbent** (judge-approved) `2d637e13c274a004` x · bag5 · global

- search: 260/1111 caught [0.2101, 0.2598] · 4/585 flagged [0.0027, 0.0174]
- validation: 74/314 caught [0.1921, 0.2856] · 0/175 flagged [0.0, 0.0215]
- validation types: none 74/314
- escapes (validation, 1% point): 490.8–642.1 per 1,000 (240–314 of 489); no checker 642.1

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | x · bag5 · global | `2d637e13c274a004` | 260/1111 caught [0.2101, 0.2598] · 4/585 flagged [0.0027, 0.0174] | 0.8585 | - |
| 2 | x · gbm_deep · global | `07a173f4ba400021` | 229/1111 caught [0.1834, 0.2309] · 4/585 flagged [0.0027, 0.0174] | 0.8565 | - |
| 3 | x · logreg · global | `d437c7b616d2534c` | 54/1111 caught [0.0374, 0.0629] · 5/585 flagged [0.0037, 0.0199] | 0.8475 | - |

### Validated `07a173f4ba400021` x · gbm_deep · global — FAILS GATES

- validation 1%: 81/314 caught [0.2127, 0.3091] · 2/175 flagged [0.0031, 0.0407]; 5%: 156/314 caught [0.4419, 0.5518] · 10/175 flagged [0.0313, 0.102]; AUC 0.8447
- validation types: none 81/314
- escapes after retry + second check (validation, 1% point): 476.5–642.1 per 1,000 (233–314 of 489); no checker 642.1
- shuffled labels: AUC 0.4935, caught 8/1111 [0.0037, 0.0141]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | **FAIL** | 2/175 flagged, Wilson [0.0031, 0.0407] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | search:none 260->229/1111 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.2127, 0.3091], fa [0.0031, 0.0407] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4981±0.0189 (within-fold 0.4995), catch-FA -0.0003, real AUC p=0.0196 | group null (n=50): AUC 0.499±0.0237 (within-fold 0.5042), catch-FA -0.0013, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.4635} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 81 vs incumbent 74 |

### Validated `d437c7b616d2534c` x · logreg · global — FAILS GATES

- validation 1%: 15/314 caught [0.0292, 0.0773] · 0/175 flagged [0.0, 0.0215]; 5%: 155/314 caught [0.4387, 0.5487] · 15/175 flagged [0.0526, 0.1366]; AUC 0.8021
- validation types: none 15/314
- escapes after retry + second check (validation, 1% point): 611.5–642.1 per 1,000 (299–314 of 489); no checker 642.1
- shuffled labels: AUC 0.5126, caught 14/1111 [0.0075, 0.021]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/175 flagged, Wilson [0.0, 0.0215] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 74->15/314; search:none 260->54/1111 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.0292, 0.0773], fa [0.0, 0.0215] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.5053±0.0184 (within-fold 0.5058), catch-FA -0.0005, real AUC p=0.0196 | group null (n=50): AUC 0.5003±0.0218 (within-fold 0.5013), catch-FA -0.0001, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.4635} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 15 vs incumbent 74 |

**Miss triage (search split, best config, 1% point):** 851 misses of 1111 failures; learnable from recorded signals 24; needs a missing signal 827. **Ceiling 284/1111 (25.6%)**, at the union's cost of 10/585 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 827
