# Batch b10_sim_cam — includes SIMULATION

gates.py sha256 `53d16347f73f67961c830abf9c3f422dc36678a6789a4c4dba356cd400cb90d6` · git `ab883ae135` · 247.6 min · Tue Dec  8 12:36:18 2026

Counts are caught/failures and flagged/good at the **1% point** (cut at 0.9%, conformal on search out-of-fold good scores), with Wilson 95% intervals. Validation is the gate; search is 5-fold GroupKFold out-of-fold. The real-data sealed 20% is held out from this system but earlier project rounds saw those recordings.

## SIMULATION — sim:cam

data sha `99cdc2fdc09454f7` · split sha `bffa498ab53ef4ef` · 9 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (judge-approved) `6fc294b05b6183ad` robot · gbm · global

- search: 1374/1798 caught [0.744, 0.7832] · 67/7202 flagged [0.0073, 0.0118]
- validation: 932/1514 caught [0.5908, 0.6398] · 32/3286 flagged [0.0069, 0.0137]
- validation types: dropped 122/122, half_seated 73/120, heldout:foreign_object 66/133, heldout:key_rotated 165/165, heldout:premature_release 80/152, heldout:retract_snag 0/157, heldout:wedged 130/156, heldout:wrong_hole 1/147, jammed 108/108, misaligned 138/138, slip 49/116
- escapes (validation, 1% point): 121.2–315.4 per 1,000 (582–1514 of 4800); no checker 315.4

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | robot+cam · gbm_deep · global | `ee24232c2997dc10` | 1715/1798 caught [0.9431, 0.9626] · 65/7202 flagged [0.0071, 0.0115] | 0.9961 | sensor |
| 2 | robot+cam · gbm_deep · per_type | `81f03de357014ffc` | 1715/1798 caught [0.9431, 0.9626] · 63/7202 flagged [0.0068, 0.0112] | 0.9961 | sensor |
| 3 | robot+cam · logreg · per_type | `45a43198e0e0d796` | 1706/1798 caught [0.9377, 0.9581] · 67/7202 flagged [0.0073, 0.0118] | 0.9953 | sensor |
| 4 | robot+cam · logreg · global | `b5fe75bb6ce76a92` | 1702/1798 caught [0.9352, 0.9561] · 62/7202 flagged [0.0067, 0.011] | 0.9953 | sensor |
| 5 | cam · gbm_deep · per_type | `4928037eae36f757` | 1543/1798 caught [0.8413, 0.8735] · 101/7202 flagged [0.0116, 0.017] | 0.9823 | sensor |
| 6 | cam · gbm_deep · global | `d15fe551c00a472b` | 1537/1798 caught [0.8378, 0.8704] · 64/7202 flagged [0.007, 0.0113] | 0.9823 | sensor |
| 7 | cam · logreg · per_type | `d44429886062c291` | 1501/1798 caught [0.8169, 0.8513] · 90/7202 flagged [0.0102, 0.0153] | 0.9827 | sensor |
| 8 | cam · logreg · global | `4d84a2c0bea97ace` | 1483/1798 caught [0.8065, 0.8417] · 65/7202 flagged [0.0071, 0.0115] | 0.9827 | sensor |

### Validated `ee24232c2997dc10` robot+cam · gbm_deep · global — FAILS GATES

- validation 1%: 1256/1514 caught [0.8098, 0.8477] · 23/3286 flagged [0.0047, 0.0105]; 5%: 1320/1514 caught [0.8541, 0.8878] · 171/3286 flagged [0.045, 0.0602]; AUC 0.9529
- validation types: dropped 122/122, half_seated 105/120, heldout:foreign_object 93/133, heldout:key_rotated 165/165, heldout:premature_release 137/152, heldout:retract_snag 133/157, heldout:wedged 147/156, heldout:wrong_hole 0/147, jammed 108/108, misaligned 138/138, slip 108/116
- escapes after retry + second check (validation, 1% point): 53.8–315.4 per 1,000 (258–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.497, caught 14/1798 [0.0046, 0.013]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 23/3286 flagged, Wilson [0.0047, 0.0105] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:heldout:wrong_hole 1->0/147 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.8098, 0.8477], fa [0.0047, 0.0105] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4999±0.0086 (within-fold 0.5004), catch-FA 0.0, real AUC p=0.0196 | group null (n=50): AUC 0.4991±0.009 (within-fold 0.4996), catch-FA -0.0004, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.6023} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 1256 vs incumbent 932 |

### Validated `81f03de357014ffc` robot+cam · gbm_deep · per_type — FAILS GATES

- validation 1%: 1260/1514 caught [0.8126, 0.8502] · 29/3286 flagged [0.0062, 0.0126]; 5%: 1317/1514 caught [0.852, 0.8859] · 171/3286 flagged [0.045, 0.0602]; AUC 0.9529
- validation types: dropped 122/122, half_seated 104/120, heldout:foreign_object 95/133, heldout:key_rotated 165/165, heldout:premature_release 140/152, heldout:retract_snag 134/157, heldout:wedged 147/156, heldout:wrong_hole 0/147, jammed 108/108, misaligned 138/138, slip 107/116
- escapes after retry + second check (validation, 1% point): 52.9–315.4 per 1,000 (254–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.497, caught 17/1798 [0.0059, 0.0151]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 29/3286 flagged, Wilson [0.0062, 0.0126] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:heldout:wrong_hole 1->0/147 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.8126, 0.8502], fa [0.0062, 0.0126] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4999±0.0086 (within-fold 0.5004), catch-FA -0.0, real AUC p=0.0196 | group null (n=50): AUC 0.4991±0.009 (within-fold 0.4996), catch-FA -0.0003, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.6023} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 1260 vs incumbent 932 |

### Validated `45a43198e0e0d796` robot+cam · logreg · per_type — FAILS GATES

- validation 1%: 1319/1514 caught [0.8534, 0.8871] · 37/3286 flagged [0.0082, 0.0155]; 5%: 1387/1514 caught [0.9011, 0.929] · 167/3286 flagged [0.0438, 0.0589]; AUC 0.9559
- validation types: dropped 122/122, half_seated 105/120, heldout:foreign_object 98/133, heldout:key_rotated 153/165, heldout:premature_release 130/152, heldout:retract_snag 131/157, heldout:wedged 147/156, heldout:wrong_hole 81/147, jammed 108/108, misaligned 137/138, slip 107/116
- escapes after retry + second check (validation, 1% point): 40.6–315.4 per 1,000 (195–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.5127, caught 16/1798 [0.0055, 0.0144]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | **FAIL** | 37/3286 flagged, Wilson [0.0082, 0.0155] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:heldout:key_rotated 165->153/165; val:misaligned 138->137/138; search:jammed 366->362/366 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.8534, 0.8871], fa [0.0082, 0.0155] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4998±0.0092 (within-fold 0.5), catch-FA 0.0008, real AUC p=0.0196 | group null (n=50): AUC 0.4996±0.0098 (within-fold 0.4998), catch-FA -0.0002, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.6023} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 1319 vs incumbent 932 |

**Miss triage (search split, best config, 1% point):** 83 misses of 1798 failures; learnable from recorded signals 35; needs a missing signal 48. **Ceiling 1750/1798 (97.3%)**, at the union's cost of 328/7202 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- SIMULATION half_seated: no sensor in this batch separates it: 24
- SIMULATION slip: no sensor in this batch separates it: 24

## SIMULATION — sim:tapcam

data sha `99cdc2fdc09454f7` · split sha `bffa498ab53ef4ef` · 9 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (judge-approved) `8cc842684ff83d63` tap+cam · gbm · global

- search: 1798/1798 caught [0.9979, 1.0] · 69/7202 flagged [0.0076, 0.0121]
- validation: 1368/1514 caught [0.8877, 0.9174] · 18/3286 flagged [0.0035, 0.0086]
- validation types: dropped 122/122, half_seated 120/120, heldout:foreign_object 133/133, heldout:key_rotated 165/165, heldout:premature_release 152/152, heldout:retract_snag 157/157, heldout:wedged 156/156, heldout:wrong_hole 1/147, jammed 108/108, misaligned 138/138, slip 116/116
- escapes (validation, 1% point): 30.4–315.4 per 1,000 (146–1514 of 4800); no checker 315.4

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | robot+tap+cam · gbm_deep · global | `1f07176d2e8c3349` | 1798/1798 caught [0.9979, 1.0] · 63/7202 flagged [0.0068, 0.0112] | 1.0 | sensor |
| 2 | robot+tap+cam · gbm_deep · per_type | `53cfb248bed909b5` | 1798/1798 caught [0.9979, 1.0] · 67/7202 flagged [0.0073, 0.0118] | 1.0 | sensor |
| 3 | tap+cam · gbm_deep · global | `d0417a9c8de9c35e` | 1798/1798 caught [0.9979, 1.0] · 67/7202 flagged [0.0073, 0.0118] | 1.0 | sensor |
| 4 | tap+cam · gbm_deep · per_type | `57c9426f1d64c9b4` | 1798/1798 caught [0.9979, 1.0] · 71/7202 flagged [0.0078, 0.0124] | 1.0 | sensor |
| 5 | tap+cam · gbm · global | `8cc842684ff83d63` | 1798/1798 caught [0.9979, 1.0] · 69/7202 flagged [0.0076, 0.0121] | 1.0 | sensor |
| 6 | robot+tap+cam · logreg · global | `94673ab624d1b1b3` | 1797/1798 caught [0.9969, 0.9999] · 66/7202 flagged [0.0072, 0.0116] | 1.0 | sensor |
| 7 | robot+tap+cam · logreg · per_type | `cc93459c6cdc1923` | 1797/1798 caught [0.9969, 0.9999] · 65/7202 flagged [0.0071, 0.0115] | 1.0 | sensor |
| 8 | tap+cam · logreg · per_type | `dcab46f940a60eb2` | 1788/1798 caught [0.9898, 0.997] · 63/7202 flagged [0.0068, 0.0112] | 0.9997 | sensor |

### Validated `1f07176d2e8c3349` robot+tap+cam · gbm_deep · global — FAILS GATES

- validation 1%: 1367/1514 caught [0.887, 0.9168] · 23/3286 flagged [0.0047, 0.0105]; 5%: 1369/1514 caught [0.8884, 0.918] · 102/3286 flagged [0.0256, 0.0375]; AUC 0.9482
- validation types: dropped 122/122, half_seated 120/120, heldout:foreign_object 133/133, heldout:key_rotated 165/165, heldout:premature_release 152/152, heldout:retract_snag 157/157, heldout:wedged 156/156, heldout:wrong_hole 0/147, jammed 108/108, misaligned 138/138, slip 116/116
- escapes after retry + second check (validation, 1% point): 30.6–315.4 per 1,000 (147–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.5058, caught 8/1798 [0.0023, 0.0088]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 23/3286 flagged, Wilson [0.0047, 0.0105] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:heldout:wrong_hole 1->0/147 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.887, 0.9168], fa [0.0047, 0.0105] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4994±0.0099 (within-fold 0.4999), catch-FA 0.0002, real AUC p=0.0196 | group null (n=50): AUC 0.499±0.0087 (within-fold 0.4994), catch-FA 0.0, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.6023} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 1367 vs incumbent 1368 |

### Validated `53cfb248bed909b5` robot+tap+cam · gbm_deep · per_type — FAILS GATES

- validation 1%: 1366/1514 caught [0.8863, 0.9162] · 13/3286 flagged [0.0023, 0.0068]; 5%: 1369/1514 caught [0.8884, 0.918] · 133/3286 flagged [0.0343, 0.0478]; AUC 0.9482
- validation types: dropped 122/122, half_seated 120/120, heldout:foreign_object 132/133, heldout:key_rotated 165/165, heldout:premature_release 152/152, heldout:retract_snag 157/157, heldout:wedged 156/156, heldout:wrong_hole 0/147, jammed 108/108, misaligned 138/138, slip 116/116
- escapes after retry + second check (validation, 1% point): 30.8–315.4 per 1,000 (148–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.5058, caught 8/1798 [0.0023, 0.0088]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 13/3286 flagged, Wilson [0.0023, 0.0068] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:heldout:foreign_object 133->132/133; val:heldout:wrong_hole 1->0/147 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.8863, 0.9162], fa [0.0023, 0.0068] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.4994±0.0099 (within-fold 0.4999), catch-FA -0.0, real AUC p=0.0196 | group null (n=50): AUC 0.499±0.0087 (within-fold 0.4994), catch-FA 0.0, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.6023} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 1366 vs incumbent 1368 |

### Validated `d0417a9c8de9c35e` tap+cam · gbm_deep · global — FAILS GATES

- validation 1%: 1368/1514 caught [0.8877, 0.9174] · 22/3286 flagged [0.0044, 0.0101]; 5%: 1370/1514 caught [0.8891, 0.9187] · 109/3286 flagged [0.0276, 0.0399]; AUC 0.9627
- validation types: dropped 122/122, half_seated 120/120, heldout:foreign_object 133/133, heldout:key_rotated 165/165, heldout:premature_release 152/152, heldout:retract_snag 157/157, heldout:wedged 156/156, heldout:wrong_hole 1/147, jammed 108/108, misaligned 138/138, slip 116/116
- escapes after retry + second check (validation, 1% point): 30.4–315.4 per 1,000 (146–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.4945, caught 10/1798 [0.003, 0.0102]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 22/3286 flagged, Wilson [0.0044, 0.0101] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.8877, 0.9174], fa [0.0044, 0.0101] |
| 5_shuffled_label_leak_test | PASS | row null (n=50): AUC 0.5011±0.0087 (within-fold 0.5016), catch-FA 0.0001, real AUC p=0.0196 | group null (n=50): AUC 0.5±0.01 (within-fold 0.5004), catch-FA -0.0001, real AUC p=0.0196 |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True, 'adjacent_group_label_auc_within_0.30_0.70': True, 'adjacent_group_label_auc': 0.6023} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 1368 vs incumbent 1368 |

**Miss triage (search split, best config, 1% point):** 0 misses of 1798 failures; learnable from recorded signals 0; needs a missing signal 0. **Ceiling 1798/1798 (100.0%)**, at the union's cost of 267/7202 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

