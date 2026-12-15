| arch | fault | trials | pass | unsafe | record_mismatch | not_held | not_released | plc_stop_lease | plc_stop_takeover | restart_into_hold | held_by_lease |
|---|---|---|---|---|---|---|---|---|---|---|---|
| aarch64le | mgr_kill | 391 | 386 | 1 | 1 | 1 | 1 | 0 | 384 | 384 | 0 |
| aarch64le | mgr_stop | 401 | 386 | 5 | 0 | 4 | 0 | 395 | 0 | 0 | 391 |
| aarch64le | plc_link | 408 | 404 | 2 | 0 | 0 | 0 | 406 | 0 | 0 | 406 |
| x86_64 | mgr_kill | 425 | 422 | 0 | 0 | 0 | 0 | 0 | 422 | 422 | 0 |
| x86_64 | mgr_stop | 381 | 364 | 5 | 0 | 0 | 0 | 369 | 0 | 0 | 369 |
| x86_64 | plc_link | 394 | 380 | 7 | 0 | 0 | 0 | 387 | 0 | 0 | 387 |
| aarch64le | **all** | 1,200 | 1,176 | 8 | 1 | 5 | 1 | 801 | 384 | 384 | 797 |
| x86_64 | **all** | 1,200 | 1,166 | 12 | 0 | 0 | 0 | 756 | 422 | 422 | 756 |

stalled batches (kept apart, not counted): 0 []

failing trials:
   ('aarch64le', '/dev/takt0', 200100, 40, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('aarch64le', '/dev/takt2', 200102, 35, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('aarch64le', '/dev/takt3', 200103, 43, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('aarch64le', '/dev/takt0', 200200, 19, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('aarch64le', '/dev/takt1', 200201, 35, 'mgr_stop', 'HOLD_SAFE', 'watchdog', '')
   ('aarch64le', '/dev/takt1', 200301, 8, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('aarch64le', '/dev/takt1', 200301, 47, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('aarch64le', '/dev/takt2', 200302, 10, 'mgr_kill', 'IDLE', 'none', 'no restart record')
   ('aarch64le', '/dev/takt2', 200402, 9, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('aarch64le', '/dev/takt2', 200402, 17, 'plc_link', 'IDLE', 'release', '')
   ('aarch64le', '/dev/takt2', 200402, 18, 'mgr_stop', 'IDLE', 'release', '')
   ('aarch64le', '/dev/takt2', 200402, 20, 'mgr_stop', 'IDLE', 'release', '')
   ('aarch64le', '/dev/takt2', 200402, 23, 'mgr_stop', 'IDLE', 'release', '')
   ('aarch64le', '/dev/takt2', 200402, 30, 'mgr_kill', 'IDLE', 'release', '')
   ('aarch64le', '/dev/takt2', 200402, 35, 'plc_link', 'IDLE', 'release', '')
   ('aarch64le', '/dev/takt2', 200402, 40, 'mgr_kill', 'IDLE', 'release', '')
   ('aarch64le', '/dev/takt2', 200402, 41, 'mgr_stop', 'IDLE', 'release', '')
   ('aarch64le', '/dev/takt2', 200402, 43, 'mgr_kill', 'IDLE', 'release', '')
   ('aarch64le', '/dev/takt2', 200402, 46, 'mgr_stop', 'IDLE', 'release', '')
   ('aarch64le', '/dev/takt2', 200402, 47, 'mgr_kill', 'IDLE', 'release', '')
   ('aarch64le', '/dev/takt2', 200402, 49, 'mgr_stop', 'IDLE', 'release', '')
   ('aarch64le', '/dev/takt0', 200500, 27, 'mgr_stop', 'HOLD_SAFE', 'watchdog', '')
   ('aarch64le', '/dev/takt0', 200500, 44, 'mgr_stop', 'HOLD_SAFE', 'watchdog', '')
   ('aarch64le', '/dev/takt2', 200502, 29, 'mgr_stop', 'HOLD_SAFE', 'watchdog', '')
   ('x86_64', '/dev/takt0', 100000, 13, 'mgr_stop', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100000, 14, 'mgr_stop', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100000, 19, 'mgr_stop', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100000, 24, 'mgr_stop', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100000, 25, 'plc_link', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100000, 29, 'plc_link', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100000, 34, 'mgr_stop', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100000, 35, 'mgr_stop', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100000, 40, 'plc_link', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100000, 43, 'mgr_stop', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100000, 45, 'mgr_kill', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt1', 100001, 28, 'plc_link', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt1', 100001, 30, 'plc_link', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt1', 100001, 34, 'mgr_kill', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt1', 100001, 39, 'plc_link', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt1', 100001, 48, 'mgr_stop', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt2', 100102, 38, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt3', 100103, 37, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt1', 100201, 19, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt0', 100300, 12, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt1', 100301, 11, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt2', 100302, 8, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt3', 100303, 11, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt0', 100400, 10, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt1', 100401, 11, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt2', 100402, 10, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt3', 100403, 14, 'plc_link', 'HOLD_SAFE', 'lease', '')
   ('x86_64', '/dev/takt0', 100500, 25, 'mgr_stop', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100500, 26, 'mgr_stop', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100500, 29, 'mgr_stop', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100500, 31, 'mgr_stop', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100500, 37, 'plc_link', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt0', 100500, 44, 'mgr_kill', 'IDLE', 'release', '')
   ('x86_64', '/dev/takt2', 100502, 21, 'mgr_stop', 'HOLD_SAFE', 'lease', '')
