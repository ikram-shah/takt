# Miss analysis per REAL dataset (search split, out-of-fold, 1% point)

Learnable = caught by some other robot-valid config in the batch. Needs a signal = missed by every config, named by rule. Ceilings: the union of all configs (optimistic; its own false alarms shown) and a budgeted ensemble that stays under 1% false alarms.

| dataset | failures | best config caught · flagged | misses | learnable | needs a signal | union ceiling (flagged) | budgeted ensemble <1% FA |
|---|---|---|---|---|---|---|---|
| reassemble | 273 | 192 · 19/2439 | 81 | 31 | 50 | 223 (197/2439) | 197 at 24/2439 (2 configs) |
| hsr | 196 | 137 · 1/71 | 59 | 21 | 38 | 158 (10/71) | 0 at 0/71 (0 configs) |
| droid:CLVR | 278 | 70 · 1/268 | 208 | 23 | 185 | 93 (8/268) | 88 at 2/268 (3 configs) |
| droid:RAIL | 1733 | 645 · 5/565 | 1088 | 113 | 975 | 758 (18/565) | 645 at 5/565 (1 configs) |
| droid:RPL | 524 | 136 · 4/493 | 388 | 61 | 327 | 197 (17/493) | 136 at 4/493 (1 configs) |
| droid:TRI | 1111 | 260 · 4/585 | 851 | 43 | 808 | 303 (12/585) | 289 at 5/585 (2 configs) |
| droid:IRIS | 137 | 43 · 1/105 | 94 | 9 | 85 | 52 (2/105) | 49 at 1/105 (2 configs) |
| droid:PennPAL | 85 | 9 · 9/63 | 76 | 7 | 69 | 16 (10/63) | 0 at 0/63 (0 configs) |
| cria_lto | 174 | 111 · 2/126 | 63 | 21 | 42 | 132 (78/126) | 108 at 1/126 (8 configs) |

## reassemble

- needs a signal not recorded (50): post-step part state (verify tap / part camera); only the operator's retry shows it: 37; unknown: no recorded or named signal separates it: 12; post-release state of the placed part (fixture camera / part-present sensor): 1
- incumbent / baseline on validation: 63/82 caught at 9/814; misses: post-step part state (verify tap / part camera); only the operator's retry shows it: 14; unknown: no recorded or named signal separates it: 3; post-release state of the placed part (fixture camera / part-present sensor): 2

## hsr

- needs a signal not recorded (38): finger contact / grip force in the robot hand: 19; scene camera on the handover zone (drop after the robot let go): 19
- incumbent / baseline on validation: 39/65 caught at 1/24; misses: scene camera on the handover zone (drop after the robot let go): 16; finger contact / grip force in the robot hand: 10

## droid:CLVR

- needs a signal not recorded (185): wrist force/torque or a task-aware camera check (DROID is proprioception only): 185
- incumbent / baseline on validation: 36/113 caught at 3/118; misses: wrist force/torque or a task-aware camera check (DROID is proprioception only): 77

## droid:RAIL

- needs a signal not recorded (975): wrist force/torque or a task-aware camera check (DROID is proprioception only): 975
- incumbent / baseline on validation: 105/769 caught at 0/186; misses: wrist force/torque or a task-aware camera check (DROID is proprioception only): 664

## droid:RPL

- needs a signal not recorded (327): wrist force/torque or a task-aware camera check (DROID is proprioception only): 327
- incumbent / baseline on validation: 4/40 caught at 0/75; misses: wrist force/torque or a task-aware camera check (DROID is proprioception only): 36

## droid:TRI

- needs a signal not recorded (808): wrist force/torque or a task-aware camera check (DROID is proprioception only): 808
- incumbent / baseline on validation: 72/314 caught at 0/175; misses: wrist force/torque or a task-aware camera check (DROID is proprioception only): 242

## droid:IRIS — excluded: outcome near-determined by collector

- needs a signal not recorded (85): wrist force/torque or a task-aware camera check (DROID is proprioception only): 85
- incumbent / baseline on validation: 9/41 caught at 0/82; misses: wrist force/torque or a task-aware camera check (DROID is proprioception only): 32

## droid:PennPAL — 3 validation failures: undecidable

- needs a signal not recorded (69): wrist force/torque or a task-aware camera check (DROID is proprioception only): 69
- incumbent / baseline on validation: 0/3 caught at 0/15; misses: wrist force/torque or a task-aware camera check (DROID is proprioception only): 3

## cria_lto — CRIA leave-task-out; labels confounded with collection session; the best signal is a depth reading of the final plug height

- needs a signal not recorded (42): post-step check (verify pull/tap or a part camera); CRIA records the insertion itself only: 42
- incumbent / baseline on validation: 49/85 caught at 0/65; misses: post-step check (verify pull/tap or a part camera); CRIA records the insertion itself only: 36
