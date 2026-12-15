# Batch b02_sim — includes SIMULATION

gates.py sha256 `4cfb0b417b809dad24d86ec6a1239931aee605027a632e34616bda79c52c7706` · git `890af4047c` (experiments/system dirty) · 7.3 min · Mon Dec  7 19:57:20 2026

Counts are caught/failures and flagged/good at the **1% point** (cut at 0.9%, conformal on search out-of-fold good scores), with Wilson 95% intervals. Validation is the gate; search is 5-fold GroupKFold out-of-fold. The real-data sealed 20% is held out from this system but earlier project rounds saw those recordings.

## SIMULATION — sim:none

data sha `99cdc2fdc09454f7` · split sha `bffa498ab53ef4ef` · 6 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `6fc294b05b6183ad` robot · gbm · global

- search: 1374/1798 caught [0.744, 0.7832] · 67/7202 flagged [0.0073, 0.0118]
- validation: 932/1514 caught [0.5908, 0.6398] · 32/3286 flagged [0.0069, 0.0137]
- validation types: dropped 122/122, half_seated 73/120, heldout:foreign_object 66/133, heldout:key_rotated 165/165, heldout:premature_release 80/152, heldout:retract_snag 0/157, heldout:wedged 130/156, heldout:wrong_hole 1/147, jammed 108/108, misaligned 138/138, slip 49/116
- escapes (validation, 1% point): 121.2–315.4 per 1,000 (582–1514 of 4800); no checker 315.4

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | robot · gbm · per_type | `7a89cb1bed8a175b` | 1375/1798 caught [0.7446, 0.7838] · 64/7202 flagged [0.007, 0.0113] | 0.9592 | - |
| 2 | robot · gbm · global | `6fc294b05b6183ad` | 1374/1798 caught [0.744, 0.7832] · 67/7202 flagged [0.0073, 0.0118] | 0.9592 | - |
| 3 | robot · logreg · per_type | `751bf2c1e08fa575` | 1304/1798 caught [0.7042, 0.7454] · 65/7202 flagged [0.0071, 0.0115] | 0.9593 | - |
| 4 | robot · logreg · global | `a0a018309b2f92f8` | 1300/1798 caught [0.7019, 0.7432] · 62/7202 flagged [0.0067, 0.011] | 0.9593 | - |
| 5 | robot · goodonly · per_type | `568da6ad163384ea` | 821/1798 caught [0.4337, 0.4797] · 62/7202 flagged [0.0067, 0.011] | 0.8044 | - |
| 6 | robot · goodonly · global | `e5eafa18df16bda2` | 687/1798 caught [0.3599, 0.4048] · 64/7202 flagged [0.007, 0.0113] | 0.8044 | - |

### Validated `7a89cb1bed8a175b` robot · gbm · per_type — FAILS GATES

- validation 1%: 926/1514 caught [0.5868, 0.6359] · 34/3286 flagged [0.0074, 0.0144]; 5%: 1069/1514 caught [0.6826, 0.7285] · 233/3286 flagged [0.0626, 0.0802]; AUC 0.854
- validation types: dropped 122/122, half_seated 71/120, heldout:foreign_object 65/133, heldout:key_rotated 165/165, heldout:premature_release 79/152, heldout:retract_snag 1/157, heldout:wedged 130/156, heldout:wrong_hole 1/147, jammed 108/108, misaligned 138/138, slip 46/116
- escapes after retry + second check (validation, 1% point): 122.5–315.4 per 1,000 (588–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.5016, caught 21/1798 [0.0077, 0.0178]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | **FAIL** | 34/3286 flagged, Wilson [0.0074, 0.0144] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:half_seated 73->71/120; val:heldout:foreign_object 66->65/133; val:heldout:premature_release 80->79/152; val:slip 49->46/116; search:slip 128->125/365 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.5868, 0.6359], fa [0.0074, 0.0144] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5016, catch 21/1798 Wilson [0.0077, 0.0178] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 926 vs incumbent 932 |

### Validated `751bf2c1e08fa575` robot · logreg · per_type — FAILS GATES

- validation 1%: 705/1514 caught [0.4406, 0.4908] · 25/3286 flagged [0.0052, 0.0112]; 5%: 890/1514 caught [0.5629, 0.6124] · 172/3286 flagged [0.0452, 0.0605]; AUC 0.8025
- validation types: dropped 119/122, half_seated 49/120, heldout:foreign_object 54/133, heldout:key_rotated 63/165, heldout:premature_release 1/152, heldout:retract_snag 1/157, heldout:wedged 91/156, heldout:wrong_hole 42/147, jammed 101/108, misaligned 137/138, slip 47/116
- escapes after retry + second check (validation, 1% point): 168.5–315.4 per 1,000 (809–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.5116, caught 18/1798 [0.0063, 0.0158]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 25/3286 flagged, Wilson [0.0052, 0.0112] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:dropped 122->119/122; val:half_seated 73->49/120; val:heldout:foreign_object 66->54/133; val:heldout:key_rotated 165->63/165; val:heldout:premature_release 80->1/152; val:heldout:wedged 130->91/156; val:jammed 108->101/108; val:misaligned 138->137/138; val:slip 49->47/116; search:dropped 359->357/359; search:half_seated 171->145/358; search:jammed 366->357/366; search:slip 128->95/365 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.4406, 0.4908], fa [0.0052, 0.0112] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5116, catch 18/1798 Wilson [0.0063, 0.0158] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 705 vs incumbent 932 |

### Validated `a0a018309b2f92f8` robot · logreg · global — FAILS GATES

- validation 1%: 706/1514 caught [0.4413, 0.4915] · 26/3286 flagged [0.0054, 0.0116]; 5%: 895/1514 caught [0.5662, 0.6157] · 165/3286 flagged [0.0433, 0.0582]; AUC 0.8025
- validation types: dropped 119/122, half_seated 51/120, heldout:foreign_object 52/133, heldout:key_rotated 64/165, heldout:premature_release 1/152, heldout:retract_snag 1/157, heldout:wedged 91/156, heldout:wrong_hole 42/147, jammed 100/108, misaligned 137/138, slip 48/116
- escapes after retry + second check (validation, 1% point): 168.3–315.4 per 1,000 (808–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.5116, caught 21/1798 [0.0077, 0.0178]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 26/3286 flagged, Wilson [0.0054, 0.0116] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:dropped 122->119/122; val:half_seated 73->51/120; val:heldout:foreign_object 66->52/133; val:heldout:key_rotated 165->64/165; val:heldout:premature_release 80->1/152; val:heldout:wedged 130->91/156; val:jammed 108->100/108; val:misaligned 138->137/138; val:slip 49->48/116; search:dropped 359->357/359; search:half_seated 171->143/358; search:jammed 366->355/366; search:slip 128->95/365 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.4413, 0.4915], fa [0.0054, 0.0116] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5116, catch 21/1798 Wilson [0.0077, 0.0178] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 706 vs incumbent 932 |

**Miss triage (search split, best config, 1% point):** 423 misses of 1798 failures; learnable from recorded signals 103; needs a missing signal 320. **Ceiling 1478/1798 (82.2%)** — learnable = caught out-of-fold at the 1% point by some config in this batch (union: an upper bound).

- SIMULATION slip: no sensor in this batch separates it: 180
- SIMULATION half_seated: no sensor in this batch separates it: 140

## SIMULATION — sim:tap

data sha `99cdc2fdc09454f7` · split sha `bffa498ab53ef4ef` · 13 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `6fc294b05b6183ad` robot · gbm · global

- search: 1374/1798 caught [0.744, 0.7832] · 67/7202 flagged [0.0073, 0.0118]
- validation: 932/1514 caught [0.5908, 0.6398] · 32/3286 flagged [0.0069, 0.0137]
- validation types: dropped 122/122, half_seated 73/120, heldout:foreign_object 66/133, heldout:key_rotated 165/165, heldout:premature_release 80/152, heldout:retract_snag 0/157, heldout:wedged 130/156, heldout:wrong_hole 1/147, jammed 108/108, misaligned 138/138, slip 49/116
- escapes (validation, 1% point): 121.2–315.4 per 1,000 (582–1514 of 4800); no checker 315.4

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | robot+tap · gbm · global | `de0067ede24eb1eb` | 1798/1798 caught [0.9979, 1.0] · 68/7202 flagged [0.0075, 0.012] | 1.0 | sensor |
| 2 | robot+tap · gbm · per_type | `fe5d7bf9f47d2d7d` | 1798/1798 caught [0.9979, 1.0] · 105/7202 flagged [0.0121, 0.0176] | 1.0 | sensor |
| 3 | robot+tap · logreg · global | `2555c35fd8647420` | 1798/1798 caught [0.9979, 1.0] · 67/7202 flagged [0.0073, 0.0118] | 1.0 | sensor |
| 4 | robot+tap · logreg · per_type | `66635d7529f04b1a` | 1798/1798 caught [0.9979, 1.0] · 64/7202 flagged [0.007, 0.0113] | 1.0 | sensor |
| 5 | tap · gbm · global | `56d492dd77b54edb` | 1798/1798 caught [0.9979, 1.0] · 70/7202 flagged [0.0077, 0.0123] | 1.0 | sensor |
| 6 | tap · gbm · per_type | `d17f7cc0ffdb75ac` | 1798/1798 caught [0.9979, 1.0] · 128/7202 flagged [0.015, 0.0211] | 1.0 | sensor |
| 7 | tap · logreg · per_type | `caec851423e2db5d` | 1783/1798 caught [0.9863, 0.9949] · 65/7202 flagged [0.0071, 0.0115] | 0.9993 | sensor |
| 8 | tap · logreg · global | `114f09ee9b996fd6` | 1781/1798 caught [0.9849, 0.9941] · 61/7202 flagged [0.0066, 0.0109] | 0.9993 | sensor |

### Validated `de0067ede24eb1eb` robot+tap · gbm · global — FAILS GATES

- validation 1%: 1367/1514 caught [0.887, 0.9168] · 12/3286 flagged [0.0021, 0.0064]; 5%: 1373/1514 caught [0.8912, 0.9205] · 221/3286 flagged [0.0592, 0.0763]; AUC 0.9547
- validation types: dropped 122/122, half_seated 120/120, heldout:foreign_object 133/133, heldout:key_rotated 165/165, heldout:premature_release 152/152, heldout:retract_snag 157/157, heldout:wedged 156/156, heldout:wrong_hole 0/147, jammed 108/108, misaligned 138/138, slip 116/116
- escapes after retry + second check (validation, 1% point): 30.6–315.4 per 1,000 (147–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.4992, caught 13/1798 [0.0042, 0.0123]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 12/3286 flagged, Wilson [0.0021, 0.0064] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:heldout:wrong_hole 1->0/147 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.887, 0.9168], fa [0.0021, 0.0064] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4992, catch 13/1798 Wilson [0.0042, 0.0123] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 1367 vs incumbent 932 |

### Validated `fe5d7bf9f47d2d7d` robot+tap · gbm · per_type — ALL GATES PASS

- validation 1%: 1368/1514 caught [0.8877, 0.9174] · 23/3286 flagged [0.0047, 0.0105]; 5%: 1380/1514 caught [0.8961, 0.9248] · 236/3286 flagged [0.0635, 0.0812]; AUC 0.9547
- validation types: dropped 122/122, half_seated 120/120, heldout:foreign_object 133/133, heldout:key_rotated 165/165, heldout:premature_release 152/152, heldout:retract_snag 157/157, heldout:wedged 156/156, heldout:wrong_hole 1/147, jammed 108/108, misaligned 138/138, slip 116/116
- escapes after retry + second check (validation, 1% point): 30.4–315.4 per 1,000 (146–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.4992, caught 10/1798 [0.003, 0.0102]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 23/3286 flagged, Wilson [0.0047, 0.0105] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.8877, 0.9174], fa [0.0047, 0.0105] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4992, catch 10/1798 Wilson [0.003, 0.0102] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 1368 vs incumbent 932 |

### Validated `2555c35fd8647420` robot+tap · logreg · global — ALL GATES PASS

- validation 1%: 1424/1514 caught [0.9275, 0.9514] · 23/3286 flagged [0.0047, 0.0105]; 5%: 1427/1514 caught [0.9297, 0.9532] · 145/3286 flagged [0.0376, 0.0517]; AUC 0.9569
- validation types: dropped 122/122, half_seated 120/120, heldout:foreign_object 133/133, heldout:key_rotated 165/165, heldout:premature_release 152/152, heldout:retract_snag 146/157, heldout:wedged 156/156, heldout:wrong_hole 68/147, jammed 108/108, misaligned 138/138, slip 116/116
- escapes after retry + second check (validation, 1% point): 18.8–315.4 per 1,000 (90–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.5153, caught 21/1798 [0.0077, 0.0178]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 23/3286 flagged, Wilson [0.0047, 0.0105] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.9275, 0.9514], fa [0.0047, 0.0105] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5153, catch 21/1798 Wilson [0.0077, 0.0178] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 1424 vs incumbent 932 |

**Miss triage (search split, best config, 1% point):** 0 misses of 1798 failures; learnable from recorded signals 0; needs a missing signal 0. **Ceiling 1798/1798 (100.0%)** — learnable = caught out-of-fold at the 1% point by some config in this batch (union: an upper bound).


## SIMULATION — sim:cam

data sha `99cdc2fdc09454f7` · split sha `bffa498ab53ef4ef` · 13 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `6fc294b05b6183ad` robot · gbm · global

- search: 1374/1798 caught [0.744, 0.7832] · 67/7202 flagged [0.0073, 0.0118]
- validation: 932/1514 caught [0.5908, 0.6398] · 32/3286 flagged [0.0069, 0.0137]
- validation types: dropped 122/122, half_seated 73/120, heldout:foreign_object 66/133, heldout:key_rotated 165/165, heldout:premature_release 80/152, heldout:retract_snag 0/157, heldout:wedged 130/156, heldout:wrong_hole 1/147, jammed 108/108, misaligned 138/138, slip 49/116
- escapes (validation, 1% point): 121.2–315.4 per 1,000 (582–1514 of 4800); no checker 315.4

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | robot+cam · gbm · per_type | `7e5cfd498ebe78fd` | 1716/1798 caught [0.9437, 0.9631] · 65/7202 flagged [0.0071, 0.0115] | 0.9955 | sensor |
| 2 | robot+cam · gbm · global | `05147c66a084b766` | 1712/1798 caught [0.9413, 0.9611] · 64/7202 flagged [0.007, 0.0113] | 0.9955 | sensor |
| 3 | robot+cam · logreg · per_type | `45a43198e0e0d796` | 1706/1798 caught [0.9377, 0.9581] · 67/7202 flagged [0.0073, 0.0118] | 0.9953 | sensor |
| 4 | robot+cam · logreg · global | `b5fe75bb6ce76a92` | 1702/1798 caught [0.9352, 0.9561] · 62/7202 flagged [0.0067, 0.011] | 0.9953 | sensor |
| 5 | cam · gbm · per_type | `61ef3f3c29e230e1` | 1555/1798 caught [0.8483, 0.8799] · 64/7202 flagged [0.007, 0.0113] | 0.9836 | sensor |
| 6 | cam · gbm · global | `96cc7cfb70bd4e63` | 1547/1798 caught [0.8436, 0.8757] · 64/7202 flagged [0.007, 0.0113] | 0.9836 | sensor |
| 7 | cam · logreg · per_type | `d44429886062c291` | 1501/1798 caught [0.8169, 0.8513] · 90/7202 flagged [0.0102, 0.0153] | 0.9827 | sensor |
| 8 | cam · logreg · global | `4d84a2c0bea97ace` | 1483/1798 caught [0.8065, 0.8417] · 65/7202 flagged [0.0071, 0.0115] | 0.9827 | sensor |

### Validated `7e5cfd498ebe78fd` robot+cam · gbm · per_type — FAILS GATES

- validation 1%: 1270/1514 caught [0.8195, 0.8565] · 32/3286 flagged [0.0069, 0.0137]; 5%: 1323/1514 caught [0.8562, 0.8896] · 227/3286 flagged [0.0609, 0.0783]; AUC 0.9407
- validation types: dropped 122/122, half_seated 107/120, heldout:foreign_object 98/133, heldout:key_rotated 165/165, heldout:premature_release 142/152, heldout:retract_snag 134/157, heldout:wedged 148/156, heldout:wrong_hole 0/147, jammed 108/108, misaligned 138/138, slip 108/116
- escapes after retry + second check (validation, 1% point): 50.8–315.4 per 1,000 (244–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.4989, caught 13/1798 [0.0042, 0.0123]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 32/3286 flagged, Wilson [0.0069, 0.0137] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:heldout:wrong_hole 1->0/147; search:misaligned 350->349/350 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.8195, 0.8565], fa [0.0069, 0.0137] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4989, catch 13/1798 Wilson [0.0042, 0.0123] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 1270 vs incumbent 932 |

### Validated `05147c66a084b766` robot+cam · gbm · global — FAILS GATES

- validation 1%: 1272/1514 caught [0.8208, 0.8578] · 32/3286 flagged [0.0069, 0.0137]; 5%: 1329/1514 caught [0.8603, 0.8934] · 225/3286 flagged [0.0603, 0.0776]; AUC 0.9407
- validation types: dropped 122/122, half_seated 108/120, heldout:foreign_object 100/133, heldout:key_rotated 165/165, heldout:premature_release 138/152, heldout:retract_snag 136/157, heldout:wedged 149/156, heldout:wrong_hole 0/147, jammed 108/108, misaligned 138/138, slip 108/116
- escapes after retry + second check (validation, 1% point): 50.4–315.4 per 1,000 (242–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.4989, caught 13/1798 [0.0042, 0.0123]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 32/3286 flagged, Wilson [0.0069, 0.0137] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:heldout:wrong_hole 1->0/147 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.8208, 0.8578], fa [0.0069, 0.0137] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4989, catch 13/1798 Wilson [0.0042, 0.0123] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 1272 vs incumbent 932 |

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
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5127, catch 16/1798 Wilson [0.0055, 0.0144] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 1319 vs incumbent 932 |

**Miss triage (search split, best config, 1% point):** 82 misses of 1798 failures; learnable from recorded signals 36; needs a missing signal 46. **Ceiling 1752/1798 (97.4%)** — learnable = caught out-of-fold at the 1% point by some config in this batch (union: an upper bound).

- SIMULATION slip: no sensor in this batch separates it: 23
- SIMULATION half_seated: no sensor in this batch separates it: 23

## SIMULATION — sim:tapcam

data sha `99cdc2fdc09454f7` · split sha `bffa498ab53ef4ef` · 13 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `6fc294b05b6183ad` robot · gbm · global

- search: 1374/1798 caught [0.744, 0.7832] · 67/7202 flagged [0.0073, 0.0118]
- validation: 932/1514 caught [0.5908, 0.6398] · 32/3286 flagged [0.0069, 0.0137]
- validation types: dropped 122/122, half_seated 73/120, heldout:foreign_object 66/133, heldout:key_rotated 165/165, heldout:premature_release 80/152, heldout:retract_snag 0/157, heldout:wedged 130/156, heldout:wrong_hole 1/147, jammed 108/108, misaligned 138/138, slip 49/116
- escapes (validation, 1% point): 121.2–315.4 per 1,000 (582–1514 of 4800); no checker 315.4

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | robot+tap+cam · gbm · global | `c92a4eef629dfb46` | 1798/1798 caught [0.9979, 1.0] · 64/7202 flagged [0.007, 0.0113] | 1.0 | sensor |
| 2 | robot+tap+cam · gbm · per_type | `08dacbd5b682c3a7` | 1798/1798 caught [0.9979, 1.0] · 71/7202 flagged [0.0078, 0.0124] | 1.0 | sensor |
| 3 | tap+cam · gbm · global | `8cc842684ff83d63` | 1798/1798 caught [0.9979, 1.0] · 69/7202 flagged [0.0076, 0.0121] | 1.0 | sensor |
| 4 | tap+cam · gbm · per_type | `f0849898bcbaee58` | 1798/1798 caught [0.9979, 1.0] · 84/7202 flagged [0.0094, 0.0144] | 1.0 | sensor |
| 5 | robot+tap+cam · logreg · global | `94673ab624d1b1b3` | 1797/1798 caught [0.9969, 0.9999] · 66/7202 flagged [0.0072, 0.0116] | 1.0 | sensor |
| 6 | robot+tap+cam · logreg · per_type | `cc93459c6cdc1923` | 1797/1798 caught [0.9969, 0.9999] · 65/7202 flagged [0.0071, 0.0115] | 1.0 | sensor |
| 7 | tap+cam · logreg · per_type | `dcab46f940a60eb2` | 1788/1798 caught [0.9898, 0.997] · 63/7202 flagged [0.0068, 0.0112] | 0.9997 | sensor |
| 8 | tap+cam · logreg · global | `849513691bbbba21` | 1786/1798 caught [0.9884, 0.9962] · 64/7202 flagged [0.007, 0.0113] | 0.9997 | sensor |

### Validated `c92a4eef629dfb46` robot+tap+cam · gbm · global — FAILS GATES

- validation 1%: 1367/1514 caught [0.887, 0.9168] · 19/3286 flagged [0.0037, 0.009]; 5%: 1368/1514 caught [0.8877, 0.9174] · 79/3286 flagged [0.0193, 0.0299]; AUC 0.9474
- validation types: dropped 122/122, half_seated 120/120, heldout:foreign_object 133/133, heldout:key_rotated 165/165, heldout:premature_release 152/152, heldout:retract_snag 157/157, heldout:wedged 156/156, heldout:wrong_hole 0/147, jammed 108/108, misaligned 138/138, slip 116/116
- escapes after retry + second check (validation, 1% point): 30.6–315.4 per 1,000 (147–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.4965, caught 11/1798 [0.0034, 0.0109]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 19/3286 flagged, Wilson [0.0037, 0.009] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:heldout:wrong_hole 1->0/147 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.887, 0.9168], fa [0.0037, 0.009] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4965, catch 11/1798 Wilson [0.0034, 0.0109] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 1367 vs incumbent 932 |

### Validated `08dacbd5b682c3a7` robot+tap+cam · gbm · per_type — FAILS GATES

- validation 1%: 1366/1514 caught [0.8863, 0.9162] · 11/3286 flagged [0.0019, 0.006]; 5%: 1368/1514 caught [0.8877, 0.9174] · 64/3286 flagged [0.0153, 0.0248]; AUC 0.9474
- validation types: dropped 122/122, half_seated 120/120, heldout:foreign_object 132/133, heldout:key_rotated 165/165, heldout:premature_release 152/152, heldout:retract_snag 157/157, heldout:wedged 156/156, heldout:wrong_hole 0/147, jammed 108/108, misaligned 138/138, slip 116/116
- escapes after retry + second check (validation, 1% point): 30.8–315.4 per 1,000 (148–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.4965, caught 11/1798 [0.0034, 0.0109]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 11/3286 flagged, Wilson [0.0019, 0.006] |
| 2_no_type_with_50plus_failures_drops | **FAIL** | val:heldout:wrong_hole 1->0/147 |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.8863, 0.9162], fa [0.0019, 0.006] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.4965, catch 11/1798 Wilson [0.0034, 0.0109] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 1366 vs incumbent 932 |

### Validated `8cc842684ff83d63` tap+cam · gbm · global — ALL GATES PASS

- validation 1%: 1368/1514 caught [0.8877, 0.9174] · 18/3286 flagged [0.0035, 0.0086]; 5%: 1370/1514 caught [0.8891, 0.9187] · 95/3286 flagged [0.0237, 0.0352]; AUC 0.9531
- validation types: dropped 122/122, half_seated 120/120, heldout:foreign_object 133/133, heldout:key_rotated 165/165, heldout:premature_release 152/152, heldout:retract_snag 157/157, heldout:wedged 156/156, heldout:wrong_hole 1/147, jammed 108/108, misaligned 138/138, slip 116/116
- escapes after retry + second check (validation, 1% point): 30.4–315.4 per 1,000 (146–1514 of 4800); no checker 315.4
- shuffled labels: AUC 0.5058, caught 15/1798 [0.0051, 0.0137]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 18/3286 flagged, Wilson [0.0035, 0.0086] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | no small types |
| 4_wilson_cis_present | PASS | catch [0.8877, 0.9174], fa [0.0035, 0.0086] |
| 5_shuffled_label_leak_test | PASS | shuffled AUC 0.5058, catch 15/1798 Wilson [0.0051, 0.0137] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | PASS | 1368 vs incumbent 932 |

**Miss triage (search split, best config, 1% point):** 0 misses of 1798 failures; learnable from recorded signals 0; needs a missing signal 0. **Ceiling 1798/1798 (100.0%)** — learnable = caught out-of-fold at the 1% point by some config in this batch (union: an upper bound).

