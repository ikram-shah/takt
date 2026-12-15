# Batch b06_real_v3

gates.py sha256 `53d16347f73f67961c830abf9c3f422dc36678a6789a4c4dba356cd400cb90d6` · git `a18191c4fb` · 366.7 min · Tue Dec  8 02:43:27 2026

Counts are caught/failures and flagged/good at the **1% point** (cut at 0.9%, conformal on search out-of-fold good scores), with Wilson 95% intervals. Validation is the gate; search is 5-fold GroupKFold out-of-fold. The real-data sealed 20% is held out from this system but earlier project rounds saw those recordings.

## reassemble

data sha `4845229263331b86` · split sha `d5aabb97bed6d378` · 4 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `387fb47d252c143b` stat+post · gbm · global

- search: 190/273 caught [0.639, 0.7475] · 20/2439 flagged [0.0053, 0.0126]
- validation: 63/82 caught [0.6662, 0.8463] · 9/814 flagged [0.0058, 0.0209]
- validation types: insert 27/35, pick 11/11, place 1/5, remove 24/31
- escapes (validation, 1% point): 21.2–42.4 per 1,000 (19–38 of 896); no checker 91.5; recovered 35, held 8, flagged with no observed retry 19

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | stat+rich+post+chronos · gbm · global | `bf61a68e7027d087` | 192/273 caught [0.6466, 0.7544] · 19/2439 flagged [0.005, 0.0121] | 0.9634 | post_window |
| 2 | stat+rich+post+chronos+hand · gbm · global | `f6a579fd5261f73d` | 190/273 caught [0.639, 0.7475] · 21/2439 flagged [0.0056, 0.0131] | 0.9612 | post_window |
| 3 | stat+post · gbm · global | `387fb47d252c143b` | 190/273 caught [0.639, 0.7475] · 20/2439 flagged [0.0053, 0.0126] | 0.9654 | post_window |
| 4 | stat+rich+post+chronos · gbm · per_type | `bfc3ac6bbab3b4ca` | 189/273 caught [0.6352, 0.7441] · 20/2439 flagged [0.0053, 0.0126] | 0.9634 | post_window |

### Validated `bf61a68e7027d087` stat+rich+post+chronos · gbm · global — FAILS GATES

- validation 1%: 64/82 caught [0.6795, 0.8564] · 8/814 flagged [0.005, 0.0193]; 5%: 74/82 caught [0.8191, 0.9497] · 31/814 flagged [0.027, 0.0535]; AUC 0.9785
- validation types: insert 28/35, pick 11/11, place 1/5, remove 24/31; not-retried failures 21/27
- escapes after retry + second check (validation, 1% point): 21.2–41.3 per 1,000 (19–37 of 896); no checker 91.5; recovered 36, held 8, flagged with no observed retry 18
- shuffled labels: AUC 0.527, caught 4/273 [0.0057, 0.0371]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 8/814 flagged, Wilson [0.005, 0.0193] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | search:remove 50->49/68 |
| 3_small_types_not_decided | PASS | reported only: ['insert', 'pick', 'place', 'remove'] |
| 4_wilson_cis_present | PASS | catch [0.6795, 0.8564], fa [0.005, 0.0193] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4918±0.0258 (within-fold 0.4952), catch-FA -0.0016, real AUC p=0.0196 | group null (n=50): AUC 0.5038±0.0255 (within-fold 0.5084), catch-FA -0.0, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.4735} |
| 7_operator_retry_leak_control | **FAIL** | not-retried failures caught 21/27 (incumbent 22) |
| 8_beats_incumbent | PASS | 64 vs incumbent 63 |

### Validated `f6a579fd5261f73d` stat+rich+post+chronos+hand · gbm · global — FAILS GATES

- validation 1%: 61/82 caught [0.64, 0.826] · 7/814 flagged [0.0042, 0.0176]; 5%: 75/82 caught [0.8341, 0.958] · 34/814 flagged [0.03, 0.0578]; AUC 0.9824
- validation types: insert 26/35, pick 11/11, place 1/5, remove 23/31; not-retried failures 21/27
- escapes after retry + second check (validation, 1% point): 23.4–43.5 per 1,000 (21–39 of 896); no checker 91.5; recovered 34, held 7, flagged with no observed retry 18
- shuffled labels: AUC 0.5466, caught 7/273 [0.0125, 0.052]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 7/814 flagged, Wilson [0.0042, 0.0176] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | search:pick 42->41/53; search:remove 50->48/68 |
| 3_small_types_not_decided | PASS | reported only: ['insert', 'pick', 'place', 'remove'] |
| 4_wilson_cis_present | PASS | catch [0.64, 0.826], fa [0.0042, 0.0176] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4904±0.0235 (within-fold 0.4933), catch-FA 0.0001, real AUC p=0.0196 | group null (n=50): AUC 0.5042±0.024 (within-fold 0.5091), catch-FA -0.0008, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.4735} |
| 7_operator_retry_leak_control | **FAIL** | not-retried failures caught 21/27 (incumbent 22) |
| 8_beats_incumbent | **FAIL** | 61 vs incumbent 63 |

### Validated `bfc3ac6bbab3b4ca` stat+rich+post+chronos · gbm · per_type — FAILS GATES

- validation 1%: 65/82 caught [0.6928, 0.8663] · 5/814 flagged [0.0026, 0.0143]; 5%: 73/82 caught [0.8044, 0.9412] · 45/814 flagged [0.0416, 0.0732]; AUC 0.9785
- validation types: insert 26/35, pick 11/11, place 2/5, remove 26/31; not-retried failures 23/27
- escapes after retry + second check (validation, 1% point): 20.1–42.4 per 1,000 (18–38 of 896); no checker 91.5; recovered 36, held 7, flagged with no observed retry 20
- shuffled labels: AUC 0.527, caught 3/273 [0.0037, 0.0318]
- too-good flags: validation catch > search catch + 10 points

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 5/814 flagged, Wilson [0.0026, 0.0143] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | search:insert 98->92/145 |
| 3_small_types_not_decided | PASS | reported only: ['insert', 'pick', 'place', 'remove'] |
| 4_wilson_cis_present | PASS | catch [0.6928, 0.8663], fa [0.0026, 0.0143] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4918±0.0258 (within-fold 0.4952), catch-FA -0.0017, real AUC p=0.0196 | group null (n=50): AUC 0.5038±0.0255 (within-fold 0.5084), catch-FA -0.0004, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.4735} |
| 7_operator_retry_leak_control | PASS | not-retried failures caught 23/27 (incumbent 22) |
| 8_beats_incumbent | PASS | 65 vs incumbent 63 |

**Miss triage (search split, best config, 1% point):** 81 misses of 273 failures; learnable from recorded signals 16; needs a missing signal 65. **Ceiling 208/273 (76.2%)**, at the union's cost of 35/2439 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- post-step part state (verify tap / part camera); only the operator's retry shows it: 47
- unknown: no recorded or named signal separates it: 17
- post-release state of the placed part (fixture camera / part-present sensor): 1

## hsr

data sha `f4b2931a219e7a44` · split sha `f8f8021d65eee84a` · 3 configs · validation looks 2/3 (+ incumbent)

**Incumbent** (judge-approved) `d8ae9b7784b7362b` ftj · logreg · global

- search: 131/196 caught [0.5998, 0.7305] · 1/71 flagged [0.0025, 0.0756]
- validation: 41/65 caught [0.5092, 0.7377] · 0/24 flagged [0.0, 0.138]
- validation types: drop 11/28, no approach 16/16, no grasp/release 14/21
- escapes (validation, 1% point): 269.7–730.3 per 1,000 (24–65 of 89); no checker 730.3

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | quarters · gbm · global | `9a41431e4566b088` | 137/196 caught [0.6314, 0.7589] · 1/71 flagged [0.0025, 0.0756] | 0.891 | - |
| 2 | quarters · gbm · per_type | `d08838e9c59d7d5c` | 137/196 caught [0.6314, 0.7589] · 1/71 flagged [0.0025, 0.0756] | 0.891 | - |
| 3 | ftj · logreg · global | `d8ae9b7784b7362b` | 131/196 caught [0.5998, 0.7305] · 1/71 flagged [0.0025, 0.0756] | 0.8872 | - |

### Validated `9a41431e4566b088` quarters · gbm · global — FAILS GATES

- validation 1%: 43/65 caught [0.5404, 0.7647] · 1/24 flagged [0.0074, 0.2024]; 5%: 43/65 caught [0.5404, 0.7647] · 2/24 flagged [0.0232, 0.2585]; AUC 0.8808
- validation types: drop 9/28, no approach 16/16, no grasp/release 18/21
- escapes after retry + second check (validation, 1% point): 247.2–730.3 per 1,000 (22–65 of 89); no checker 730.3
- shuffled labels: AUC 0.49, caught 4/196 [0.008, 0.0513]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | **FAIL** | 1/24 flagged, Wilson [0.0074, 0.2024] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['drop', 'no approach', 'no grasp/release'] |
| 4_wilson_cis_present | PASS | catch [0.5404, 0.7647], fa [0.0074, 0.2024] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4889±0.042 (within-fold 0.4959), catch-FA -0.0073, real AUC p=0.0196 | group null (n=50): AUC 0.4896±0.0553 (within-fold 0.498), catch-FA -0.0006, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.4736} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 43 vs incumbent 41 |

### Validated `d08838e9c59d7d5c` quarters · gbm · per_type — FAILS GATES

- validation 1%: 43/65 caught [0.5404, 0.7647] · 1/24 flagged [0.0074, 0.2024]; 5%: 43/65 caught [0.5404, 0.7647] · 1/24 flagged [0.0074, 0.2024]; AUC 0.8808
- validation types: drop 9/28, no approach 16/16, no grasp/release 18/21
- escapes after retry + second check (validation, 1% point): 247.2–730.3 per 1,000 (22–65 of 89); no checker 730.3
- shuffled labels: AUC 0.49, caught 5/196 [0.0109, 0.0583]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | **FAIL** | 1/24 flagged, Wilson [0.0074, 0.2024] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['drop', 'no approach', 'no grasp/release'] |
| 4_wilson_cis_present | PASS | catch [0.5404, 0.7647], fa [0.0074, 0.2024] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4889±0.042 (within-fold 0.4959), catch-FA -0.01, real AUC p=0.0196 | group null (n=50): AUC 0.4896±0.0553 (within-fold 0.498), catch-FA -0.0007, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.4736} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 43 vs incumbent 41 |

**Miss triage (search split, best config, 1% point):** 59 misses of 196 failures; learnable from recorded signals 8; needs a missing signal 51. **Ceiling 145/196 (74.0%)**, at the union's cost of 2/71 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- finger contact / grip force in the robot hand: 28
- scene camera on the handover zone (drop after the robot let go): 23

## droid:CLVR

data sha `2db3e853fe8fa6d8` · split sha `4f1be614773fd9c7` · 3 configs · validation looks 2/3 (+ incumbent)

**Incumbent** (judge-approved) `2d637e13c274a004` x · bag5 · global

- search: 70/278 caught [0.2044, 0.306] · 1/268 flagged [0.0007, 0.0208]
- validation: 53/113 caught [0.3796, 0.5605] · 1/118 flagged [0.0015, 0.0464]
- validation types: none 53/113
- escapes (validation, 1% point): 259.7–489.2 per 1,000 (60–113 of 231); no checker 489.2

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | x · bag5 · global | `2d637e13c274a004` | 70/278 caught [0.2044, 0.306] · 1/268 flagged [0.0007, 0.0208] | 0.863 | - |
| 2 | x · logreg · global | `d437c7b616d2534c` | 18/278 caught [0.0413, 0.1] · 1/268 flagged [0.0007, 0.0208] | 0.7806 | - |
| 3 | x · goodonly · global | `87a3d3cd4cba1e34` | 16/278 caught [0.0357, 0.0914] · 6/268 flagged [0.0103, 0.048] | 0.6687 | - |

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

### Validated `87a3d3cd4cba1e34` x · goodonly · global — FAILS GATES

- validation 1%: 7/113 caught [0.0303, 0.1224] · 1/118 flagged [0.0015, 0.0464]; 5%: 44/113 caught [0.3045, 0.4815] · 5/118 flagged [0.0182, 0.0954]; AUC 0.7588
- validation types: none 7/113
- escapes after retry + second check (validation, 1% point): 458.9–489.2 per 1,000 (106–113 of 231); no checker 489.2
- shuffled labels: AUC 0.4724, caught 0/278 [0.0, 0.0136]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 1/118 flagged, Wilson [0.0015, 0.0464] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 53->7/113; search:none 70->16/278 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.0303, 0.1224], fa [0.0015, 0.0464] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.5036±0.0241 (within-fold 0.5048), catch-FA -0.0003, real AUC p=0.0196 | group null (n=50): AUC 0.4861±0.0429 (within-fold 0.4932), catch-FA -0.0007, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.4091} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 7 vs incumbent 53 |

**Miss triage (search split, best config, 1% point):** 208 misses of 278 failures; learnable from recorded signals 12; needs a missing signal 196. **Ceiling 82/278 (29.5%)**, at the union's cost of 8/268 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 196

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
| 2 | x · logreg · global | `d437c7b616d2534c` | 380/1733 caught [0.2004, 0.2394] · 5/565 flagged [0.0038, 0.0205] | 0.8376 | - |
| 3 | x · goodonly · global | `87a3d3cd4cba1e34` | 156/1733 caught [0.0774, 0.1044] · 10/565 flagged [0.0096, 0.0323] | 0.7113 | - |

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

### Validated `87a3d3cd4cba1e34` x · goodonly · global — FAILS GATES

- validation 1%: 52/769 caught [0.0519, 0.0876] · 0/186 flagged [0.0, 0.0202]; 5%: 135/769 caught [0.1503, 0.204] · 5/186 flagged [0.0115, 0.0614]; AUC 0.7453
- validation types: none 52/769
- escapes after retry + second check (validation, 1% point): 750.8–805.2 per 1,000 (717–769 of 955); no checker 805.2
- shuffled labels: AUC 0.5147, caught 9/1733 [0.0027, 0.0098]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/186 flagged, Wilson [0.0, 0.0202] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 260->52/769; search:none 645->156/1733 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.0519, 0.0876], fa [0.0, 0.0202] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4984±0.0121 (within-fold 0.4989), catch-FA 0.0015, real AUC p=0.0196 | group null (n=50): AUC 0.4952±0.0248 (within-fold 0.4971), catch-FA -0.0003, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.5046} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 52 vs incumbent 260 |

**Miss triage (search split, best config, 1% point):** 1088 misses of 1733 failures; learnable from recorded signals 101; needs a missing signal 987. **Ceiling 746/1733 (43.0%)**, at the union's cost of 16/565 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 987

## droid:RPL

data sha `cf058dc89b094970` · split sha `b115b11416af4084` · 3 configs · validation looks 2/3 (+ incumbent)

**Incumbent** (judge-approved) `d437c7b616d2534c` x · logreg · global

- search: 136/524 caught [0.2239, 0.2987] · 4/493 flagged [0.0032, 0.0207]
- validation: 7/40 caught [0.0875, 0.3195] · 0/75 flagged [0.0, 0.0487]
- validation types: none 7/40
- escapes (validation, 1% point): 287.0–347.8 per 1,000 (33–40 of 115); no checker 347.8

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | x · logreg · global | `d437c7b616d2534c` | 136/524 caught [0.2239, 0.2987] · 4/493 flagged [0.0032, 0.0207] | 0.855 | - |
| 2 | x · bag5 · global | `2d637e13c274a004` | 100/524 caught [0.1595, 0.2267] · 10/493 flagged [0.0111, 0.0369] | 0.8511 | - |
| 3 | x · goodonly · global | `87a3d3cd4cba1e34` | 82/524 caught [0.1279, 0.1901] · 4/493 flagged [0.0032, 0.0207] | 0.7832 | - |

### Validated `2d637e13c274a004` x · bag5 · global — FAILS GATES

- validation 1%: 8/40 caught [0.105, 0.3476] · 0/75 flagged [0.0, 0.0487]; 5%: 17/40 caught [0.2851, 0.5781] · 0/75 flagged [0.0, 0.0487]; AUC 0.9143
- validation types: none 8/40
- escapes after retry + second check (validation, 1% point): 278.3–347.8 per 1,000 (32–40 of 115); no checker 347.8
- shuffled labels: AUC 0.5034, caught 2/524 [0.001, 0.0138]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/75 flagged, Wilson [0.0, 0.0487] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | search:none 136->100/524 |
| 3_small_types_not_decided | PASS | reported only: ['none'] |
| 4_wilson_cis_present | PASS | catch [0.105, 0.3476], fa [0.0, 0.0487] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4916±0.0222 (within-fold 0.4938), catch-FA -0.0014, real AUC p=0.0196 | group null (n=50): AUC 0.435±0.0778 (within-fold 0.4752), catch-FA -0.0053, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.5337} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 8 vs incumbent 7 |

### Validated `87a3d3cd4cba1e34` x · goodonly · global — FAILS GATES

- validation 1%: 4/40 caught [0.0396, 0.2305] · 0/75 flagged [0.0, 0.0487]; 5%: 9/40 caught [0.1232, 0.375] · 2/75 flagged [0.0073, 0.0921]; AUC 0.6883
- validation types: none 4/40
- escapes after retry + second check (validation, 1% point): 313.0–347.8 per 1,000 (36–40 of 115); no checker 347.8
- shuffled labels: AUC 0.5116, caught 7/524 [0.0065, 0.0273]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/75 flagged, Wilson [0.0, 0.0487] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | search:none 136->82/524 |
| 3_small_types_not_decided | PASS | reported only: ['none'] |
| 4_wilson_cis_present | PASS | catch [0.0396, 0.2305], fa [0.0, 0.0487] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4968±0.0167 (within-fold 0.4976), catch-FA -0.0012, real AUC p=0.0196 | group null (n=50): AUC 0.4975±0.0718 (within-fold 0.5025), catch-FA -0.0037, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.5337} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 4 vs incumbent 7 |

**Miss triage (search split, best config, 1% point):** 388 misses of 524 failures; learnable from recorded signals 55; needs a missing signal 333. **Ceiling 191/524 (36.4%)**, at the union's cost of 17/493 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 333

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
| 2 | x · goodonly · global | `87a3d3cd4cba1e34` | 60/1111 caught [0.0422, 0.0689] · 4/585 flagged [0.0027, 0.0174] | 0.6857 | - |
| 3 | x · logreg · global | `d437c7b616d2534c` | 54/1111 caught [0.0374, 0.0629] · 5/585 flagged [0.0037, 0.0199] | 0.8475 | - |

### Validated `87a3d3cd4cba1e34` x · goodonly · global — FAILS GATES

- validation 1%: 18/314 caught [0.0366, 0.0888] · 2/175 flagged [0.0031, 0.0407]; 5%: 80/314 caught [0.2097, 0.3057] · 5/175 flagged [0.0123, 0.0651]; AUC 0.712
- validation types: none 18/314
- escapes after retry + second check (validation, 1% point): 605.3–642.1 per 1,000 (296–314 of 489); no checker 642.1
- shuffled labels: AUC 0.5075, caught 9/1111 [0.0043, 0.0153]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | **FAIL** | 2/175 flagged, Wilson [0.0031, 0.0407] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 74->18/314; search:none 260->60/1111 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.0366, 0.0888], fa [0.0031, 0.0407] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.5019±0.0141 (within-fold 0.5021), catch-FA -0.0012, real AUC p=0.0196 | group null (n=50): AUC 0.4978±0.0189 (within-fold 0.4979), catch-FA 0.0005, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.4635} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 18 vs incumbent 74 |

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

**Miss triage (search split, best config, 1% point):** 851 misses of 1111 failures; learnable from recorded signals 15; needs a missing signal 836. **Ceiling 275/1111 (24.8%)**, at the union's cost of 12/585 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 836
