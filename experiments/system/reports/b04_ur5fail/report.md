# Batch b04_ur5fail

gates.py sha256 `4cfb0b417b809dad24d86ec6a1239931aee605027a632e34616bda79c52c7706` · git `c41ad896f6` · 0.2 min · Mon Dec  7 20:08:49 2026

Counts are caught/failures and flagged/good at the **1% point** (cut at 0.9%, conformal on search out-of-fold good scores), with Wilson 95% intervals. Validation is the gate; search is 5-fold GroupKFold out-of-fold. The real-data sealed 20% is held out from this system but earlier project rounds saw those recordings.

## ur5fail

data sha `fa528bb896a52284` · split sha `6f1f6bcccea70b1d` · 15 configs · validation looks 3/3 (+ incumbent)

**Incumbent** (batch baseline) `d154942fe5ca09e5` before+subtask · logreg · global

- search: 1/44 caught [0.004, 0.1181] · 3/40 flagged [0.0258, 0.1986]
- validation: 0/10 caught [0.0, 0.2775] · 0/12 flagged [0.0, 0.2425]
- validation types: no_close 0/3, translation_object 0/4, wrong object state or placement 0/3
- escapes (validation, 1% point): 454.5–454.5 per 1,000 (10–10 of 22); no checker 454.5

| rank | config | sha | search 1% point | AUC | tags |
|---|---|---|---|---|---|
| 1 | after+subtask · logreg · global | `31322d6f1924c5d2` | 6/44 caught [0.064, 0.2671] · 3/40 flagged [0.0258, 0.1986] | 0.5631 | after_step_image |
| 2 | before+after+change+subtask · logreg · global | `aae1d91329936756` | 6/44 caught [0.064, 0.2671] · 4/40 flagged [0.0396, 0.2305] | 0.5477 | after_step_image |
| 3 | after+change · logreg · global | `6b166bfcd9d0c74b` | 4/44 caught [0.0359, 0.2116] · 1/40 flagged [0.0044, 0.1288] | 0.5741 | after_step_image |
| 4 | change+subtask · gbm · global | `ae164e757af03922` | 2/44 caught [0.0126, 0.1514] · 1/40 flagged [0.0044, 0.1288] | 0.4688 | after_step_image |
| 5 | before+after+change+subtask · gbm · global | `0a84b1ed4c08a3dc` | 2/44 caught [0.0126, 0.1514] · 2/40 flagged [0.0138, 0.165] | 0.4517 | after_step_image |
| 6 | before+subtask · logreg · global | `d154942fe5ca09e5` | 1/44 caught [0.004, 0.1181] · 3/40 flagged [0.0258, 0.1986] | 0.4244 | - |
| 7 | before+subtask · gbm · global | `856ab7e337afdc5b` | 1/44 caught [0.004, 0.1181] · 1/40 flagged [0.0044, 0.1288] | 0.452 | - |
| 8 | after+subtask · gbm · global | `6823bafd5c96388b` | 1/44 caught [0.004, 0.1181] · 1/40 flagged [0.0044, 0.1288] | 0.5134 | after_step_image |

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
| 5_shuffled_label_leak_test | **FAIL** | shuffled AUC 0.546, catch 4/44 Wilson [0.0359, 0.2116] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 0 vs incumbent 0 |

### Validated `aae1d91329936756` before+after+change+subtask · logreg · global — FAILS GATES

- validation 1%: 0/10 caught [0.0, 0.2775] · 0/12 flagged [0.0, 0.2425]; 5%: 0/10 caught [0.0, 0.2775] · 0/12 flagged [0.0, 0.2425]; AUC 0.6208
- validation types: no_close 0/3, translation_object 0/4, wrong object state or placement 0/3
- escapes after retry + second check (validation, 1% point): 454.5–454.5 per 1,000 (10–10 of 22); no checker 454.5
- shuffled labels: AUC 0.5256, caught 3/44 [0.0235, 0.1823]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/12 flagged, Wilson [0.0, 0.2425] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['no progress', 'no_close', 'slip', 'translation_object', 'translation_target', 'wrong object manipulated', 'wrong object state or placement', 'wrong_object'] |
| 4_wilson_cis_present | PASS | catch [0.0, 0.2775], fa [0.0, 0.2425] |
| 5_shuffled_label_leak_test | **FAIL** | shuffled AUC 0.5256, catch 3/44 Wilson [0.0235, 0.1823] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 0 vs incumbent 0 |

### Validated `6b166bfcd9d0c74b` after+change · logreg · global — FAILS GATES

- validation 1%: 0/10 caught [0.0, 0.2775] · 0/12 flagged [0.0, 0.2425]; 5%: 0/10 caught [0.0, 0.2775] · 0/12 flagged [0.0, 0.2425]; AUC 0.6375
- validation types: no_close 0/3, translation_object 0/4, wrong object state or placement 0/3
- escapes after retry + second check (validation, 1% point): 454.5–454.5 per 1,000 (10–10 of 22); no checker 454.5
- shuffled labels: AUC 0.4818, caught 3/44 [0.0235, 0.1823]
- too-good flags: none

| gate | pass | detail |
|---|---|---|
| 1_false_alarms_under_1pct | PASS | 0/12 flagged, Wilson [0.0, 0.2425] |
| 2_no_type_with_50plus_failures_drops | PASS | none (types with >= 50 failures, validation and search) |
| 3_small_types_not_decided | PASS | reported only: ['no progress', 'no_close', 'slip', 'translation_object', 'translation_target', 'wrong object manipulated', 'wrong object state or placement', 'wrong_object'] |
| 4_wilson_cis_present | PASS | catch [0.0, 0.2775], fa [0.0, 0.2425] |
| 5_shuffled_label_leak_test | **FAIL** | shuffled AUC 0.4818, catch 3/44 Wilson [0.0235, 0.1823] |
| 6_split_hygiene | PASS | {'search_validation_disjoint': True, 'sealed_not_in_working_cache': True, 'cv_folds_disjoint': True} |
| 7_operator_retry_leak_control | PASS | n/a (no operator retries in this dataset) |
| 8_beats_incumbent | **FAIL** | 0 vs incumbent 0 |

**Miss triage (search split, best config, 1% point):** 38 misses of 44 failures; learnable from recorded signals 7; needs a missing signal 31. **Ceiling 13/44 (29.5%)**, at the union's cost of 12/40 good flagged — learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown).

- instruction-aware after-image check (which object / where it should be), not just image change: 31
