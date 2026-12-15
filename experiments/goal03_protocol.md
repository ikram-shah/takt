# Goal 03, job B: scaled recovery study (protocol, fixed before the study runs)

Written and committed **before any study episode was run**. The task screening below had started, and its
results are only used by the selection rule in §3. Any later change to this protocol gets a dated entry in §9,
and results are reported both under the original rule and under the changed one.

## 1. Question
When a learned manipulation policy fails a task segment, does the supervisor's **adaptive rollback**
rescue more failures than (a) doing nothing and (b) a plain retry of the failed segment, across tasks it
was **not** tuned on?

## 2. Arms (paired, from one identical snapshot at each episode's first segment failure)
| arm | what happens at a failure of segment *i* |
|---|---|
| **control** | nothing: clear the action queue, let the policy keep running to the extended step limit |
| **plain** | move back to the checkpoint taken at the start of segment *i*; re-run *i* |
| **adaptive** | move back to the checkpoint of the **earliest segment *k* < *i* whose goal no longer holds at the moment of failure**; if none is lost, *k* = *i*. Re-run *k*…*i* |

**Rollback rule (fixed):** `rollback_target(i) = min{k < i : goal_k is false now}`, or *i* if every earlier goal
still holds. This is the rule in `takt.sim.goal03.rollback_target` and in takt-mgr
(`takt_rollback_target`).

Supervised arms apply the same rule to every later failure. Each segment gets at most **1 retry**, and a
failed retry ends the arm in HOLD_SAFE (counted as not completed). Move-back uses ordinary position commands;
objects are never reset or moved by us.

## 3. Tasks
- **Tuning tasks (≤ 3, declared):** ALOHA insertion and ALOHA transfer cube (ACT; Day 1 is where the
  adaptive rule was conceived, and their budgets and regression rules come from Day 1), and MetaWorld
  `pick-place-v3` (used to tune the MetaWorld move-back gain to 0.2). Reported separately as **tuning**.
- **Held-out tasks:** MetaWorld v3 tasks with `lerobot/smolvla_metaworld` (Apache-2.0). Selection rule,
  applied to base-policy screening only (10 episodes, seeds 900000–900009, no supervision):
  1. eligible if **2 ≤ successes ≤ 8 of 10** (the policy both works and fails);
  2. and calibration (§4) yields ≥ 5 successful episodes;
  3. rank eligible tasks by |success rate − 0.5|, ties by name. Take `peg-insert-side-v3` first if eligible
     (stated preference: one insertion task), then fill in rank order up to **8 MetaWorld tasks** in total,
     `pick-place-v3` included if eligible.
  Nothing about recovery outcomes is used to choose tasks.
- **Skipped, with reasons:**
  - **LIBERO**: lerobot's LIBERO package is pinned to Linux (`hf-libero; sys_platform == "linux"`). It can't
    run natively on this host, and emulating it isn't feasible at this scale.
  - **PushT** (diffusion_pusht): one continuous push with no task-generic segment signals. Segments would
    have to be hand-designed per task, which would defeat the held-out test.
  - No policy was dropped for licence reasons. All policies used are Apache-2.0.

## 4. Segments, budgets and failure detection (fixed rules)
- **ALOHA:** Day 1 segments, MuJoCo ground-truth milestones, Day 1 budgets (`runs/budgets.json`), Day 1
  regression rule.
- **MetaWorld:** segment signals are MetaWorld's own `info` flags: reach = `near_object`, grasp =
  `grasp_success`, finish = `success`. Per task, from **40 calibration episodes (seeds 800000–800039)**,
  using successful episodes only:
  - reach/grasp is included if it first fires no later than success in ≥ 80% of successes;
  - segments are ordered by median first-fire step; finish is always last;
  - budget per segment = longest successful duration + 50 steps.
  Regression: once past a grasp segment, `grasp_success` false for 25 consecutive steps = failure.
- A non-final goal must hold 3 consecutive steps; finish counts on its first step.
- Constants: MOVE 50 steps, HOLD 10, REGRESS 25, DEBOUNCE 3, MAX_RETRIES 1, budget margin 50.

## 5. Step limit (handled explicitly)
- The standard horizons are ALOHA 400 and MetaWorld 500 steps. All arms share an **extended limit of 2×**
  (800 / 1000). For every arm we report completion **within the standard horizon** and **within the extended
  limit**. Day 1 found every rescued episode ran past 400 steps; this design makes that visible rather than
  hiding it.

## 6. Episodes and seeds
- Study seeds start at 100000, the same for all arms (paired). Calibration (800000+) and screening
  (900000+) seeds are never reused.
- Target **≥ 10,000 study episodes** in total: 1,500 per ALOHA task and 900 per MetaWorld task (8 × 900 +
  2 × 1,500 = 10,200). If fewer than 8 MetaWorld tasks are eligible, the per-task count is raised so the total
  stays ≥ 10,000.
- The run is resumable (one JSON line per episode), sharded across background workers, CPU/MPS only.

## 7. Endpoints and statistics
- **Primary, per task:** among episodes with a segment failure, the fraction where each arm **rescues** the
  failure. Rescue means the failed segment's goal is re-achieved (control: at any step; supervised: debounced,
  which is stricter for the supervisor), or the task completes.
- **Secondary:** task completion within the extended limit and within the standard horizon, per arm, over
  **all** episodes (no-failure episodes count as complete for every arm). Completion vs task length uses
  the median successful calibration episode length and the segment count.
- **Statistics:** Wilson 95% intervals for proportions. Paired adaptive-vs-control and adaptive-vs-plain
  comparisons use an exact McNemar test per task, and pooled over the held-out tasks.
- **Headline (pre-declared):** held-out tasks pooled, failures rescued by adaptive vs control vs plain, with
  95% CIs, plus the same for completion within the standard horizon.

## 8. Reporting
Results go in `experiments/goal03_recovery.md`: every task, tuning and held-out marked, weak or negative
results included, numbers as measured. Raw per-episode lines are in `runs/goal03/study/` (git-ignored).

## 9. Changes after this protocol was committed
- **2026-12-06, implementation only (no rule change):** MetaWorld episodes use a lazy-render fast path. The
  camera frame is rendered only when SmolVLA actually reads an observation (its action queue is empty; it keeps
  no observation history, `n_obs_steps` = 1). Checked behaviour-identical: identical action sequences in 5/5
  like-for-like comparisons (3 seeds, with and without snapshot/restore), and rendering the same state twice is
  pixel-identical. Episodes recorded before the switch are kept.
- **2026-12-06, observation:** a MetaWorld episode's exact trajectory for a given seed depends on what the
  same worker process ran before (state carried across `reset`, present with and without the fast path).
  Paired arms are unaffected: all three branch from one snapshot inside one episode. Per-seed trajectories
  are not guaranteed to reproduce bit-for-bit across workers or resumes.
- **2026-12-06, scheduling:** workers run single-threaded at low priority, 2 ALOHA + 2 MetaWorld at a time,
  because the QNX fault campaign shares the host.
- **2026-12-06, added endpoint (requested):** finished parts per 100 attempts and scrap avoided vs control,
  per strategy and task (definitions in `takt/sim/goal03_analyze.py`).
