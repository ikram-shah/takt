| arch | fault | trials | pass | unsafe | late_stop | late_plc_unscheduled | record_mismatch | not_held | not_released | plc_stop_lease | plc_stop_takeover | restart_into_hold | held_by_lease |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| aarch64le | mgr_kill | 413 | 413 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 413 | 413 | 0 |
| aarch64le | mgr_stop | 400 | 394 | 4 | 4 | 4 | 0 | 2 | 0 | 400 | 0 | 0 | 398 |
| aarch64le | plc_link | 387 | 385 | 2 | 2 | 2 | 0 | 0 | 0 | 386 | 0 | 0 | 386 |
| x86_64 | mgr_kill | 413 | 412 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 412 | 413 | 0 |
| x86_64 | mgr_stop | 395 | 392 | 3 | 3 | 3 | 0 | 0 | 0 | 394 | 0 | 0 | 394 |
| x86_64 | plc_link | 392 | 386 | 6 | 6 | 5 | 0 | 1 | 0 | 390 | 0 | 0 | 390 |
| aarch64le | **all** | 1,200 | 1,192 | 6 | 6 | 6 | 0 | 2 | 0 | 786 | 413 | 413 | 784 |
| x86_64 | **all** | 1,200 | 1,190 | 10 | 10 | 8 | 1 | 1 | 0 | 784 | 412 | 413 | 784 |

stalled batches (kept apart, not counted): 0 []

failing trials:
   ('aarch64le', '/dev/takt1', 400001, 33, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('aarch64le', '/dev/takt3', 400003, 7, 'mgr_stop', 'HOLD_SAFE', 'watchdog', '')
   ('aarch64le', '/dev/takt3', 400003, 36, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('aarch64le', '/dev/takt3', 400303, 16, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('aarch64le', '/dev/takt3', 400303, 18, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('aarch64le', '/dev/takt0', 400400, 4, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('aarch64le', '/dev/takt0', 400400, 35, 'mgr_stop', 'HOLD_SAFE', 'watchdog', '')
   ('aarch64le', '/dev/takt3', 400503, 31, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt0', 300000, 33, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt1', 300001, 38, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt1', 300001, 39, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt2', 300002, 42, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt3', 300003, 35, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt1', 300301, 23, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt2', 300302, 21, 'plc_link', 'HOLD_SAFE', 'watchdog', '')
   ('x86_64', '/dev/takt0', 300400, 7, 'mgr_kill', 'HOLD_SAFE', 'restart', 'killed job has 1 outcome records')
   ('x86_64', '/dev/takt3', 300403, 7, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt1', 300501, 30, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
