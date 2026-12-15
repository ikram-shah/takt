# Batch b01r

gates.py sha256 `4cfb0b417b809dad24d86ec6a1239931aee605027a632e34616bda79c52c7706` · git `4673dca533` · 16.5 min · Mon Dec  7 20:24:04 2026

Counts are caught/failures and flagged/good at the **1% point** (cut at 0.9%, conformal on search out-of-fold good scores), with Wilson 95% intervals. Validation is the gate; search is 5-fold GroupKFold out-of-fold. The real-data sealed 20% is held out from this system but earlier project rounds saw those recordings.

## reassemble

data sha `4845229263331b86` · split sha `d5aabb97bed6d378` · 48 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `387fb47d252c143b` stat+post · gbm · global

- search: 190/273 caught [0.639, 0.7475] · 20/2439 flagged [0.0053, 0.0126]
- validation: 63/82 caught [0.6662, 0.8463] · 9/814 flagged [0.0058, 0.0209]
- validation types: insert 27/35, pick 11/11, place 1/5, remove 24/31
- escapes (validation, 1% point): 21.2–42.4 per 1,000 (19–38 of 896); no checker 91.5; recovered 35, held 8, flagged with no observed retry 19

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | stat+post+next · gbm · per_type | `81af67f8ee6d1b4d` | 254/273 caught [0.8939, 0.955] · 20/2439 flagged [0.0053, 0.0126] | 0.9943 | post_window,reads_after_step |
| 2 | stat+post+next · gbm · global | `a713a13d6f36772c` | 248/273 caught [0.8683, 0.9372] · 22/2439 flagged [0.006, 0.0136] | 0.9943 | post_window,reads_after_step |
| 3 | stat+rich+post+chronos · gbm · global | `bf61a68e7027d087` | 192/273 caught [0.6466, 0.7544] · 19/2439 flagged [0.005, 0.0121] | 0.9634 | post_window |
| 4 | stat+post · gbm · global | `387fb47d252c143b` | 190/273 caught [0.639, 0.7475] · 20/2439 flagged [0.0053, 0.0126] | 0.9654 | post_window |
| 5 | stat+rich+post+chronos+hand · gbm · global | `f6a579fd5261f73d` | 190/273 caught [0.639, 0.7475] · 21/2439 flagged [0.0056, 0.0131] | 0.9612 | post_window |
| 6 | stat+rich+post+chronos · gbm · per_type | `bfc3ac6bbab3b4ca` | 189/273 caught [0.6352, 0.7441] · 20/2439 flagged [0.0053, 0.0126] | 0.9634 | post_window |
| 7 | stat+rich+post · gbm · global | `31db02c828435d49` | 186/273 caught [0.6239, 0.7338] · 21/2439 flagged [0.0056, 0.0131] | 0.9627 | post_window |
| 8 | stat+rich+post+hand · gbm · global | `9c90e5beea04294d` | 186/273 caught [0.6239, 0.7338] · 20/2439 flagged [0.0053, 0.0126] | 0.9628 | post_window |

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
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.527, catch 4/273 Wilson [0.0057, 0.0371] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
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
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5466, catch 7/273 Wilson [0.0125, 0.052] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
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
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.527, catch 3/273 Wilson [0.0037, 0.0318] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | not-retried failures caught 23/27 (incumbent 22) |
| 8_beats_incumbent | PASS | 65 vs incumbent 63 |

**Miss triage (search split, best config, 1% point):** 81 misses of 273 failures; learnable from recorded signals 31; needs a missing signal 50. **Ceiling 223/273 (81.7%)**, at the union's cost of 197/2439 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- post-step part state (verify tap / part camera); only the operator's retry shows it: 37
- unknown: no recorded or named signal separates it: 12
- post-release state of the placed part (fixture camera / part-present sensor): 1

## hsr

data sha `f4b2931a219e7a44` · split sha `f8f8021d65eee84a` · 32 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `77c4786f503d09f7` ftj · gbm · per_type

- search: 126/196 caught [0.5736, 0.7066] · 2/71 flagged [0.0078, 0.097]
- validation: 39/65 caught [0.4786, 0.7103] · 1/24 flagged [0.0074, 0.2024]
- validation types: drop 8/28, no approach 16/16, no grasp/release 15/21
- escapes (validation, 1% point): 292.1–730.3 per 1,000 (26–65 of 89); no checker 730.3

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | quarters · gbm · global | `9a41431e4566b088` | 137/196 caught [0.6314, 0.7589] · 1/71 flagged [0.0025, 0.0756] | 0.891 | - |
| 2 | quarters · gbm · per_type | `d08838e9c59d7d5c` | 137/196 caught [0.6314, 0.7589] · 1/71 flagged [0.0025, 0.0756] | 0.891 | - |
| 3 | ftj · logreg · global | `d8ae9b7784b7362b` | 131/196 caught [0.5998, 0.7305] · 1/71 flagged [0.0025, 0.0756] | 0.8872 | - |
| 4 | ftj · logreg · per_type | `1c71fdee8c9f530b` | 131/196 caught [0.5998, 0.7305] · 1/71 flagged [0.0025, 0.0756] | 0.8872 | - |
| 5 | ftj+crop · gbm · per_type | `32c3df111e300742` | 130/196 caught [0.5945, 0.7257] · 2/71 flagged [0.0078, 0.097] | 0.8989 | post_window |
| 6 | ftj+crop · gbm · global | `2aec77a9263a8d7c` | 129/196 caught [0.5893, 0.721] · 1/71 flagged [0.0025, 0.0756] | 0.8989 | post_window |
| 7 | quarters+crop · gbm · per_type | `df5a231ea0c703d7` | 128/196 caught [0.5841, 0.7162] · 2/71 flagged [0.0078, 0.097] | 0.909 | post_window |
| 8 | ftj · gbm · global | `c63e3201d9ef347a` | 126/196 caught [0.5736, 0.7066] · 1/71 flagged [0.0025, 0.0756] | 0.8778 | - |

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
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.49, catch 4/196 Wilson [0.008, 0.0513] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 43 vs incumbent 39 |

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
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.49, catch 5/196 Wilson [0.0109, 0.0583] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 43 vs incumbent 39 |

### Validated `d8ae9b7784b7362b` ftj · logreg · global — ALL GATES PASS

- validation 1%: 41/65 caught [0.5092, 0.7377] · 0/24 flagged [0.0, 0.138]; 5%: 41/65 caught [0.5092, 0.7377] · 0/24 flagged [0.0, 0.138]; AUC 0.8538
- validation types: drop 11/28, no approach 16/16, no grasp/release 14/21
- escapes after retry + second check (validation, 1% point): 269.7–730.3 per 1,000 (24–65 of 89); no checker 730.3
- shuffled labels: AUC 0.5438, caught 4/196 [0.008, 0.0513]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/24 flagged, Wilson [0.0, 0.138] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['drop', 'no approach', 'no grasp/release'] |
| 4_wilson_cis_present | PASS | catch [0.5092, 0.7377], fa [0.0, 0.138] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5438, catch 4/196 Wilson [0.008, 0.0513] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 41 vs incumbent 39 |

**Miss triage (search split, best config, 1% point):** 59 misses of 196 failures; learnable from recorded signals 21; needs a missing signal 38. **Ceiling 158/196 (80.6%)**, at the union's cost of 10/71 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- finger contact / grip force in the robot hand: 19
- scene camera on the handover zone (drop after the robot let go): 19

## droid:CLVR

data sha `2db3e853fe8fa6d8` · split sha `4f1be614773fd9c7` · 4 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `9b1800cac3d1303d` x · gbm · global

- search: 69/278 caught [0.2011, 0.3022] · 1/268 flagged [0.0007, 0.0208]
- validation: 36/113 caught [0.2399, 0.4092] · 3/118 flagged [0.0087, 0.0721]
- validation types: none 36/113
- escapes (validation, 1% point): 333.3–489.2 per 1,000 (77–113 of 231); no checker 489.2

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | x · bag5 · global | `2d637e13c274a004` | 70/278 caught [0.2044, 0.306] · 1/268 flagged [0.0007, 0.0208] | 0.863 | - |
| 2 | x · gbm · global | `9b1800cac3d1303d` | 69/278 caught [0.2011, 0.3022] · 1/268 flagged [0.0007, 0.0208] | 0.8726 | - |
| 3 | x · logreg · global | `d437c7b616d2534c` | 18/278 caught [0.0413, 0.1] · 1/268 flagged [0.0007, 0.0208] | 0.7806 | - |
| 4 | x · goodonly · global | `87a3d3cd4cba1e34` | 16/278 caught [0.0357, 0.0914] · 6/268 flagged [0.0103, 0.048] | 0.6687 | - |

### Validated `2d637e13c274a004` x · bag5 · global — ALL GATES PASS

- validation 1%: 53/113 caught [0.3796, 0.5605] · 1/118 flagged [0.0015, 0.0464]; 5%: 72/113 caught [0.5454, 0.72] · 2/118 flagged [0.0047, 0.0597]; AUC 0.9339
- validation types: none 53/113
- escapes after retry + second check (validation, 1% point): 259.7–489.2 per 1,000 (60–113 of 231); no checker 489.2
- shuffled labels: AUC 0.4713, caught 2/278 [0.002, 0.0258]
- too-good flags: validation catch > search catch + 10 points

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 1/118 flagged, Wilson [0.0015, 0.0464] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.3796, 0.5605], fa [0.0015, 0.0464] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4713, catch 2/278 Wilson [0.002, 0.0258] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 53 vs incumbent 36 |

### Validated `d437c7b616d2534c` x · logreg · global — FAILS GATES

- validation 1%: 6/113 caught [0.0246, 0.111] · 0/118 flagged [0.0, 0.0315]; 5%: 38/113 caught [0.2558, 0.4275] · 3/118 flagged [0.0087, 0.0721]; AUC 0.8855
- validation types: none 6/113
- escapes after retry + second check (validation, 1% point): 463.2–489.2 per 1,000 (107–113 of 231); no checker 489.2
- shuffled labels: AUC 0.4845, caught 1/278 [0.0006, 0.0201]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/118 flagged, Wilson [0.0, 0.0315] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 36->6/113; search:none 69->18/278 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.0246, 0.111], fa [0.0, 0.0315] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4845, catch 1/278 Wilson [0.0006, 0.0201] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 6 vs incumbent 36 |

### Validated `87a3d3cd4cba1e34` x · goodonly · global — FAILS GATES

- validation 1%: 7/113 caught [0.0303, 0.1224] · 1/118 flagged [0.0015, 0.0464]; 5%: 44/113 caught [0.3045, 0.4815] · 5/118 flagged [0.0182, 0.0954]; AUC 0.7588
- validation types: none 7/113
- escapes after retry + second check (validation, 1% point): 458.9–489.2 per 1,000 (106–113 of 231); no checker 489.2
- shuffled labels: AUC 0.4724, caught 0/278 [0.0, 0.0136]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 1/118 flagged, Wilson [0.0015, 0.0464] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 36->7/113; search:none 69->16/278 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.0303, 0.1224], fa [0.0015, 0.0464] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4724, catch 0/278 Wilson [0.0, 0.0136] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 7 vs incumbent 36 |

**Miss triage (search split, best config, 1% point):** 208 misses of 278 failures; learnable from recorded signals 23; needs a missing signal 185. **Ceiling 93/278 (33.5%)**, at the union's cost of 8/268 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 185

## droid:IRIS

data sha `46fac04e905dcde7` · split sha `c29fc3d92228556b` · 4 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `9b1800cac3d1303d` x · gbm · global

- search: 23/137 caught [0.1146, 0.2393] · 1/105 flagged [0.0017, 0.052]
- validation: 9/41 caught [0.12, 0.3671] · 0/82 flagged [0.0, 0.0448]
- validation types: none 9/41
- escapes (validation, 1% point): 260.2–333.3 per 1,000 (32–41 of 123); no checker 333.3

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | x · logreg · global | `d437c7b616d2534c` | 43/137 caught [0.2421, 0.3958] · 1/105 flagged [0.0017, 0.052] | 0.819 | - |
| 2 | x · bag5 · global | `2d637e13c274a004` | 37/137 caught [0.2027, 0.3499] · 1/105 flagged [0.0017, 0.052] | 0.8044 | - |
| 3 | x · gbm · global | `9b1800cac3d1303d` | 23/137 caught [0.1146, 0.2393] · 1/105 flagged [0.0017, 0.052] | 0.821 | - |
| 4 | x · goodonly · global | `87a3d3cd4cba1e34` | 6/137 caught [0.0202, 0.0923] · 1/105 flagged [0.0017, 0.052] | 0.7318 | - |

### Validated `d437c7b616d2534c` x · logreg · global — ALL GATES PASS

- validation 1%: 12/41 caught [0.1761, 0.4448] · 0/82 flagged [0.0, 0.0448]; 5%: 20/41 caught [0.3425, 0.6352] · 0/82 flagged [0.0, 0.0448]; AUC 0.9081
- validation types: none 12/41
- escapes after retry + second check (validation, 1% point): 235.8–333.3 per 1,000 (29–41 of 123); no checker 333.3
- shuffled labels: AUC 0.4694, caught 1/137 [0.0013, 0.0402]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/82 flagged, Wilson [0.0, 0.0448] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['none'] |
| 4_wilson_cis_present | PASS | catch [0.1761, 0.4448], fa [0.0, 0.0448] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4694, catch 1/137 Wilson [0.0013, 0.0402] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 12 vs incumbent 9 |

### Validated `2d637e13c274a004` x · bag5 · global — ALL GATES PASS

- validation 1%: 18/41 caught [0.2989, 0.5896] · 0/82 flagged [0.0, 0.0448]; 5%: 27/41 caught [0.5055, 0.7844] · 2/82 flagged [0.0067, 0.0846]; AUC 0.8947
- validation types: none 18/41
- escapes after retry + second check (validation, 1% point): 187.0–333.3 per 1,000 (23–41 of 123); no checker 333.3
- shuffled labels: AUC 0.3746, caught 2/137 [0.004, 0.0517]
- too-good flags: validation catch > search catch + 10 points

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/82 flagged, Wilson [0.0, 0.0448] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['none'] |
| 4_wilson_cis_present | PASS | catch [0.2989, 0.5896], fa [0.0, 0.0448] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.3746, catch 2/137 Wilson [0.004, 0.0517] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 18 vs incumbent 9 |

### Validated `87a3d3cd4cba1e34` x · goodonly · global — FAILS GATES

- validation 1%: 0/41 caught [0.0, 0.0857] · 0/82 flagged [0.0, 0.0448]; 5%: 8/41 caught [0.1023, 0.3401] · 3/82 flagged [0.0125, 0.1021]; AUC 0.7052
- validation types: none 0/41
- escapes after retry + second check (validation, 1% point): 333.3–333.3 per 1,000 (41–41 of 123); no checker 333.3
- shuffled labels: AUC 0.4755, caught 1/137 [0.0013, 0.0402]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/82 flagged, Wilson [0.0, 0.0448] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | search:none 23->6/137 |
| 3_small_types_not_decided | PASS | reported only: ['none'] |
| 4_wilson_cis_present | PASS | catch [0.0, 0.0857], fa [0.0, 0.0448] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4755, catch 1/137 Wilson [0.0013, 0.0402] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 0 vs incumbent 9 |

**Miss triage (search split, best config, 1% point):** 94 misses of 137 failures; learnable from recorded signals 9; needs a missing signal 85. **Ceiling 52/137 (38.0%)**, at the union's cost of 2/105 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 85

## droid:PennPAL

data sha `7c395a242db359fc` · split sha `266b6f84bb4251dc` · 4 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `9b1800cac3d1303d` x · gbm · global

- search: 9/85 caught [0.0567, 0.1891] · 9/63 flagged [0.077, 0.2497]
- validation: 0/3 caught [0.0, 0.5615] · 0/15 flagged [0.0, 0.2039]
- validation types: none 0/3
- escapes (validation, 1% point): 166.7–166.7 per 1,000 (3–3 of 18); no checker 166.7

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | x · gbm · global | `9b1800cac3d1303d` | 9/85 caught [0.0567, 0.1891] · 9/63 flagged [0.077, 0.2497] | 0.7107 | - |
| 2 | x · bag5 · global | `2d637e13c274a004` | 8/85 caught [0.0485, 0.1749] · 10/63 flagged [0.0886, 0.2681] | 0.7206 | - |
| 3 | x · goodonly · global | `87a3d3cd4cba1e34` | 5/85 caught [0.0254, 0.1304] · 1/63 flagged [0.0028, 0.0846] | 0.7514 | - |
| 4 | x · logreg · global | `d437c7b616d2534c` | 1/85 caught [0.0021, 0.0637] · 2/63 flagged [0.0087, 0.1086] | 0.6596 | - |

### Validated `2d637e13c274a004` x · bag5 · global — FAILS GATES

- validation 1%: 0/3 caught [0.0, 0.5615] · 0/15 flagged [0.0, 0.2039]; 5%: 0/3 caught [0.0, 0.5615] · 0/15 flagged [0.0, 0.2039]; AUC 0.8889
- validation types: none 0/3
- escapes after retry + second check (validation, 1% point): 166.7–166.7 per 1,000 (3–3 of 18); no checker 166.7
- shuffled labels: AUC 0.5867, caught 1/85 [0.0021, 0.0637]
- too-good flags: shuffled AUC >= 0.55

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/15 flagged, Wilson [0.0, 0.2039] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | search:none 9->8/85 |
| 3_small_types_not_decided | PASS | reported only: ['none'] |
| 4_wilson_cis_present | PASS | catch [0.0, 0.5615], fa [0.0, 0.2039] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5867, catch 1/85 Wilson [0.0021, 0.0637] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 0 vs incumbent 0 |

### Validated `87a3d3cd4cba1e34` x · goodonly · global — FAILS GATES

- validation 1%: 0/3 caught [0.0, 0.5615] · 1/15 flagged [0.0119, 0.2982]; 5%: 0/3 caught [0.0, 0.5615] · 1/15 flagged [0.0119, 0.2982]; AUC 0.6667
- validation types: none 0/3
- escapes after retry + second check (validation, 1% point): 166.7–166.7 per 1,000 (3–3 of 18); no checker 166.7
- shuffled labels: AUC 0.6112, caught 3/85 [0.0121, 0.0987]
- too-good flags: shuffled AUC >= 0.55

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | **FAIL** | 1/15 flagged, Wilson [0.0119, 0.2982] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | search:none 9->5/85 |
| 3_small_types_not_decided | PASS | reported only: ['none'] |
| 4_wilson_cis_present | PASS | catch [0.0, 0.5615], fa [0.0119, 0.2982] |
| 5_shuffled_label_leak_test | **FAIL** | shuffled AUC 0.6112, catch 3/85 Wilson [0.0121, 0.0987] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 0 vs incumbent 0 |

### Validated `d437c7b616d2534c` x · logreg · global — FAILS GATES

- validation 1%: 0/3 caught [0.0, 0.5615] · 0/15 flagged [0.0, 0.2039]; 5%: 1/3 caught [0.0615, 0.7923] · 0/15 flagged [0.0, 0.2039]; AUC 0.6889
- validation types: none 0/3
- escapes after retry + second check (validation, 1% point): 166.7–166.7 per 1,000 (3–3 of 18); no checker 166.7
- shuffled labels: AUC 0.6123, caught 3/85 [0.0121, 0.0987]
- too-good flags: shuffled AUC >= 0.55

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/15 flagged, Wilson [0.0, 0.2039] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | search:none 9->1/85 |
| 3_small_types_not_decided | PASS | reported only: ['none'] |
| 4_wilson_cis_present | PASS | catch [0.0, 0.5615], fa [0.0, 0.2039] |
| 5_shuffled_label_leak_test | **FAIL** | shuffled AUC 0.6123, catch 3/85 Wilson [0.0121, 0.0987] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 0 vs incumbent 0 |

**Miss triage (search split, best config, 1% point):** 76 misses of 85 failures; learnable from recorded signals 7; needs a missing signal 69. **Ceiling 16/85 (18.8%)**, at the union's cost of 10/63 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 69

## droid:RAIL

data sha `5abad3c04088c7e7` · split sha `f58e4725c3fe92b5` · 4 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `9b1800cac3d1303d` x · gbm · global

- search: 349/1733 caught [0.1832, 0.2209] · 6/565 flagged [0.0049, 0.023]
- validation: 105/769 caught [0.1141, 0.1626] · 0/186 flagged [0.0, 0.0202]
- validation types: none 105/769
- escapes (validation, 1% point): 695.3–805.2 per 1,000 (664–769 of 955); no checker 805.2

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | x · bag5 · global | `2d637e13c274a004` | 645/1733 caught [0.3497, 0.3952] · 5/565 flagged [0.0038, 0.0205] | 0.875 | - |
| 2 | x · logreg · global | `d437c7b616d2534c` | 380/1733 caught [0.2004, 0.2394] · 5/565 flagged [0.0038, 0.0205] | 0.8376 | - |
| 3 | x · gbm · global | `9b1800cac3d1303d` | 349/1733 caught [0.1832, 0.2209] · 6/565 flagged [0.0049, 0.023] | 0.8711 | - |
| 4 | x · goodonly · global | `87a3d3cd4cba1e34` | 156/1733 caught [0.0774, 0.1044] · 10/565 flagged [0.0096, 0.0323] | 0.7113 | - |

### Validated `2d637e13c274a004` x · bag5 · global — ALL GATES PASS

- validation 1%: 260/769 caught [0.3055, 0.3723] · 0/186 flagged [0.0, 0.0202]; 5%: 418/769 caught [0.5082, 0.5785] · 2/186 flagged [0.003, 0.0384]; AUC 0.8955
- validation types: none 260/769
- escapes after retry + second check (validation, 1% point): 533.0–805.2 per 1,000 (509–769 of 955); no checker 805.2
- shuffled labels: AUC 0.5061, caught 32/1733 [0.0131, 0.026]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/186 flagged, Wilson [0.0, 0.0202] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.3055, 0.3723], fa [0.0, 0.0202] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5061, catch 32/1733 Wilson [0.0131, 0.026] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 260 vs incumbent 105 |

### Validated `d437c7b616d2534c` x · logreg · global — ALL GATES PASS

- validation 1%: 181/769 caught [0.2067, 0.2666] · 0/186 flagged [0.0, 0.0202]; 5%: 338/769 caught [0.4048, 0.4748] · 2/186 flagged [0.003, 0.0384]; AUC 0.8696
- validation types: none 181/769
- escapes after retry + second check (validation, 1% point): 615.7–805.2 per 1,000 (588–769 of 955); no checker 805.2
- shuffled labels: AUC 0.4932, caught 13/1733 [0.0044, 0.0128]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/186 flagged, Wilson [0.0, 0.0202] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.2067, 0.2666], fa [0.0, 0.0202] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4932, catch 13/1733 Wilson [0.0044, 0.0128] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 181 vs incumbent 105 |

### Validated `87a3d3cd4cba1e34` x · goodonly · global — FAILS GATES

- validation 1%: 52/769 caught [0.0519, 0.0876] · 0/186 flagged [0.0, 0.0202]; 5%: 135/769 caught [0.1503, 0.204] · 5/186 flagged [0.0115, 0.0614]; AUC 0.7453
- validation types: none 52/769
- escapes after retry + second check (validation, 1% point): 750.8–805.2 per 1,000 (717–769 of 955); no checker 805.2
- shuffled labels: AUC 0.5147, caught 9/1733 [0.0027, 0.0098]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/186 flagged, Wilson [0.0, 0.0202] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 105->52/769; search:none 349->156/1733 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.0519, 0.0876], fa [0.0, 0.0202] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5147, catch 9/1733 Wilson [0.0027, 0.0098] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 52 vs incumbent 105 |

**Miss triage (search split, best config, 1% point):** 1088 misses of 1733 failures; learnable from recorded signals 113; needs a missing signal 975. **Ceiling 758/1733 (43.7%)**, at the union's cost of 18/565 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 975

## droid:RPL

data sha `cf058dc89b094970` · split sha `b115b11416af4084` · 4 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `9b1800cac3d1303d` x · gbm · global

- search: 94/524 caught [0.1489, 0.2145] · 4/493 flagged [0.0032, 0.0207]
- validation: 4/40 caught [0.0396, 0.2305] · 0/75 flagged [0.0, 0.0487]
- validation types: none 4/40
- escapes (validation, 1% point): 313.0–347.8 per 1,000 (36–40 of 115); no checker 347.8

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | x · logreg · global | `d437c7b616d2534c` | 136/524 caught [0.2239, 0.2987] · 4/493 flagged [0.0032, 0.0207] | 0.855 | - |
| 2 | x · bag5 · global | `2d637e13c274a004` | 100/524 caught [0.1595, 0.2267] · 10/493 flagged [0.0111, 0.0369] | 0.8511 | - |
| 3 | x · gbm · global | `9b1800cac3d1303d` | 94/524 caught [0.1489, 0.2145] · 4/493 flagged [0.0032, 0.0207] | 0.8589 | - |
| 4 | x · goodonly · global | `87a3d3cd4cba1e34` | 82/524 caught [0.1279, 0.1901] · 4/493 flagged [0.0032, 0.0207] | 0.7832 | - |

### Validated `d437c7b616d2534c` x · logreg · global — ALL GATES PASS

- validation 1%: 7/40 caught [0.0875, 0.3195] · 0/75 flagged [0.0, 0.0487]; 5%: 20/40 caught [0.352, 0.648] · 0/75 flagged [0.0, 0.0487]; AUC 0.9267
- validation types: none 7/40
- escapes after retry + second check (validation, 1% point): 287.0–347.8 per 1,000 (33–40 of 115); no checker 347.8
- shuffled labels: AUC 0.4765, caught 13/524 [0.0146, 0.042]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/75 flagged, Wilson [0.0, 0.0487] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['none'] |
| 4_wilson_cis_present | PASS | catch [0.0875, 0.3195], fa [0.0, 0.0487] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4765, catch 13/524 Wilson [0.0146, 0.042] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 7 vs incumbent 4 |

### Validated `2d637e13c274a004` x · bag5 · global — ALL GATES PASS

- validation 1%: 8/40 caught [0.105, 0.3476] · 0/75 flagged [0.0, 0.0487]; 5%: 17/40 caught [0.2851, 0.5781] · 0/75 flagged [0.0, 0.0487]; AUC 0.9143
- validation types: none 8/40
- escapes after retry + second check (validation, 1% point): 278.3–347.8 per 1,000 (32–40 of 115); no checker 347.8
- shuffled labels: AUC 0.5034, caught 2/524 [0.001, 0.0138]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/75 flagged, Wilson [0.0, 0.0487] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['none'] |
| 4_wilson_cis_present | PASS | catch [0.105, 0.3476], fa [0.0, 0.0487] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5034, catch 2/524 Wilson [0.001, 0.0138] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 8 vs incumbent 4 |

### Validated `87a3d3cd4cba1e34` x · goodonly · global — FAILS GATES

- validation 1%: 4/40 caught [0.0396, 0.2305] · 0/75 flagged [0.0, 0.0487]; 5%: 9/40 caught [0.1232, 0.375] · 2/75 flagged [0.0073, 0.0921]; AUC 0.6883
- validation types: none 4/40
- escapes after retry + second check (validation, 1% point): 313.0–347.8 per 1,000 (36–40 of 115); no checker 347.8
- shuffled labels: AUC 0.5116, caught 7/524 [0.0065, 0.0273]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/75 flagged, Wilson [0.0, 0.0487] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | search:none 94->82/524 |
| 3_small_types_not_decided | PASS | reported only: ['none'] |
| 4_wilson_cis_present | PASS | catch [0.0396, 0.2305], fa [0.0, 0.0487] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5116, catch 7/524 Wilson [0.0065, 0.0273] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 4 vs incumbent 4 |

**Miss triage (search split, best config, 1% point):** 388 misses of 524 failures; learnable from recorded signals 61; needs a missing signal 327. **Ceiling 197/524 (37.6%)**, at the union's cost of 17/493 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 327

## droid:TRI

data sha `67ffab40ad1889e7` · split sha `76c5d9a4d77bbf7b` · 4 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `9b1800cac3d1303d` x · gbm · global

- search: 258/1111 caught [0.2083, 0.2579] · 4/585 flagged [0.0027, 0.0174]
- validation: 72/314 caught [0.1862, 0.2789] · 0/175 flagged [0.0, 0.0215]
- validation types: none 72/314
- escapes (validation, 1% point): 494.9–642.1 per 1,000 (242–314 of 489); no checker 642.1

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | x · bag5 · global | `2d637e13c274a004` | 260/1111 caught [0.2101, 0.2598] · 4/585 flagged [0.0027, 0.0174] | 0.8585 | - |
| 2 | x · gbm · global | `9b1800cac3d1303d` | 258/1111 caught [0.2083, 0.2579] · 4/585 flagged [0.0027, 0.0174] | 0.8553 | - |
| 3 | x · goodonly · global | `87a3d3cd4cba1e34` | 60/1111 caught [0.0422, 0.0689] · 4/585 flagged [0.0027, 0.0174] | 0.6857 | - |
| 4 | x · logreg · global | `d437c7b616d2534c` | 54/1111 caught [0.0374, 0.0629] · 5/585 flagged [0.0037, 0.0199] | 0.8475 | - |

### Validated `2d637e13c274a004` x · bag5 · global — ALL GATES PASS

- validation 1%: 74/314 caught [0.1921, 0.2856] · 0/175 flagged [0.0, 0.0215]; 5%: 164/314 caught [0.4671, 0.5769] · 10/175 flagged [0.0313, 0.102]; AUC 0.8368
- validation types: none 74/314
- escapes after retry + second check (validation, 1% point): 490.8–642.1 per 1,000 (240–314 of 489); no checker 642.1
- shuffled labels: AUC 0.4915, caught 8/1111 [0.0037, 0.0141]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/175 flagged, Wilson [0.0, 0.0215] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.1921, 0.2856], fa [0.0, 0.0215] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4915, catch 8/1111 Wilson [0.0037, 0.0141] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 74 vs incumbent 72 |

### Validated `87a3d3cd4cba1e34` x · goodonly · global — FAILS GATES

- validation 1%: 18/314 caught [0.0366, 0.0888] · 2/175 flagged [0.0031, 0.0407]; 5%: 80/314 caught [0.2097, 0.3057] · 5/175 flagged [0.0123, 0.0651]; AUC 0.712
- validation types: none 18/314
- escapes after retry + second check (validation, 1% point): 605.3–642.1 per 1,000 (296–314 of 489); no checker 642.1
- shuffled labels: AUC 0.5075, caught 9/1111 [0.0043, 0.0153]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | **FAIL** | 2/175 flagged, Wilson [0.0031, 0.0407] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 72->18/314; search:none 258->60/1111 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.0366, 0.0888], fa [0.0031, 0.0407] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5075, catch 9/1111 Wilson [0.0043, 0.0153] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 18 vs incumbent 72 |

### Validated `d437c7b616d2534c` x · logreg · global — FAILS GATES

- validation 1%: 15/314 caught [0.0292, 0.0773] · 0/175 flagged [0.0, 0.0215]; 5%: 155/314 caught [0.4387, 0.5487] · 15/175 flagged [0.0526, 0.1366]; AUC 0.8021
- validation types: none 15/314
- escapes after retry + second check (validation, 1% point): 611.5–642.1 per 1,000 (299–314 of 489); no checker 642.1
- shuffled labels: AUC 0.5126, caught 14/1111 [0.0075, 0.021]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/175 flagged, Wilson [0.0, 0.0215] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:none 72->15/314; search:none 258->54/1111 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.0292, 0.0773], fa [0.0, 0.0215] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5126, catch 14/1111 Wilson [0.0075, 0.021] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 15 vs incumbent 72 |

**Miss triage (search split, best config, 1% point):** 851 misses of 1111 failures; learnable from recorded signals 43; needs a missing signal 808. **Ceiling 303/1111 (27.3%)**, at the union's cost of 12/585 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- wrist force/torque or a task-aware camera check (DROID is proprioception only): 808
