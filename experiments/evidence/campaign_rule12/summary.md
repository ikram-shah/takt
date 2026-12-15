| | aarch64le | x86_64 | both |
|---|---|---|---|
| trials | 94,800 | 100,800 | 195,600 |
| injected | 72,623 | 77,621 | 150,244 |
| unsafe | 0 | 0 | 0 |
| unsafe_commit | 0 | 0 | 0 |
| unsafe_release | 0 | 0 | 0 |
| no_hold_safe | 0 | 0 | 0 |
| trace_mismatch | 0 | 0 | 0 |
| trace_tampered | 0 | 0 | 0 |
| tamper_tried | 43,578 | 46,770 | 90,348 |
| untriggered | 22,177 | 23,179 | 45,356 |
| untriggered_fail | 0 | 0 | 0 |
| harness_error | 0 | 0 | 0 |

95% upper bound on the unsafe rate (0 in 150,244): 0.0020% (rule of three 0.0020%)

end states (injected):
  HOLD_SAFE/watchdog: 91,883
  DONE/worked: 35,327
  HOLD_SAFE/interlock: 13,560
  HOLD_SAFE/unsure: 5,417
  HOLD_SAFE/budget_spent: 4,052
  HOLD_SAFE/precondition: 5
faults (injected):
  crash: 23,871
  disconnect: 23,679
  freeze: 23,883
  garbage: 23,823
  lying: 24,101
  mid-rollback crash: 6,235
  mid-rollback disconnect: 6,143
  mid-rollback freeze: 6,191
  mid-rollback garbage: 6,220
  mid-rollback lying: 6,098

stalled batches (kept apart, not counted): 0
