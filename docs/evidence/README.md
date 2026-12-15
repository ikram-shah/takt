# Evidence / walkthrough (day 1, host sim)

Everything here was produced by `scripts/make_walkthrough.py`, which replays episodes of the step-4 recovery
experiment (`takt/sim/recovery.py`, plain recovery, same seeds) with frames kept. The replays reproduced the
experiment's logged outcomes for all 5 seeds (see the `.json` next to each video).

Overlay legend (every frame):
- top line: task, seed, control step (50 Hz), MuJoCo sim time
- second line: what the supervisor is doing - `RUN <segment>`, `COMMIT <segment>` (goal confirmed by ground
  truth, checkpoint pose saved), `RECOVER` (segment failed; arms driven back to the last good pose with normal
  position commands, objects NOT reset), `RETRY`, and at the end `TASK SUCCESS` or `HOLD SAFE`
- bottom left: ground-truth signals computed from MuJoCo state (green YES / red no)
- bottom right: the env's own reward and whether its success flag has fired so far

## Videos (480x360, 25 fps)
- `walkthrough_insertion.mp4`: seed 5002 clean success; seed 5004 lift fails (both objects dropped), recover
  to grasp-complete pose, retry lift succeeds, insert succeeds; seed 5001 insert fails (peg hits socket rim),
  recover, retry fails -> hold safe.
- `walkthrough_transfer_cube.mp4`: seed 5000 clean success; seed 5007 lift fails, recover, retry, handover succeeds.

## Key frames
`walkthrough_<task>_s<seed>_<nn>_<phase>.png` = the last frame of each phase, i.e. the moment the supervisor
made a decision; `_outcome.png` is the final frame.

| moment | file |
|---|---|
| insertion: lift failed, recovering | `walkthrough_insertion_s5004_02_lift-recover.png` |
| insertion: recovered episode succeeds | `walkthrough_insertion_s5004_05_outcome.png` |
| insertion: insert retry failed -> hold safe | `walkthrough_insertion_s5001_04_outcome.png` |
| cube: lift recovered, handover done | `walkthrough_transfer_cube_s5007_05_outcome.png` |

Not committed (git-ignored, in `runs/`): 3 lerobot-eval videos per task under `runs/eval_<task>/videos/`.
