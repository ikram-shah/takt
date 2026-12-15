"""Goal 03: scaled recovery study — control vs plain retry vs adaptive rollback (protocol: experiments/goal03_protocol.md).

Per episode, the base policy runs the task segment by segment. At the FIRST segment failure (timeout or
regression) the full sim state is snapshotted and three arms continue from that identical state:

  control   no supervisor action: clear the action queue and let the policy keep running until the task
            succeeds or the extended step limit is hit.
  plain     move back to the checkpoint of the FAILED segment and re-run it, then continue supervised.
  adaptive  move back to the checkpoint of the EARLIEST segment whose goal no longer holds at the moment of
            failure (if none is lost: the failed segment itself), re-run from there, continue supervised.

Supervised arms (plain, adaptive) apply the same rule to every later failure; each segment gets at most
MAX_RETRIES retries; a failed retry ends the arm in HOLD_SAFE (fail). All arms share the same extended step
limit (EXT_FACTOR x the standard benchmark horizon); success inside the standard horizon is reported too.

Resumable: one JSON line per episode in runs/goal03/study/<task>.jsonl; finished seeds are skipped.
  MUJOCO_GL=glfw python -m takt.sim.goal03 --task metaworld:push-v3 --episodes 750
Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

# ---- fixed before the study (see protocol); tuned only on the declared tuning tasks ----------------------
MOVE_STEPS = 50       # move back to the checkpoint
HOLD_STEPS = 10       # settle there
REGRESS_STEPS = 25    # continuous loss of an earlier goal = segment failed
DEBOUNCE = 3          # a non-final segment goal must hold this many consecutive steps
MAX_RETRIES = 1       # per segment (as in takt-mgr: TAKT_MAX_RETRIES)
EXT_FACTOR = 2        # extended step limit = EXT_FACTOR x standard horizon (ALOHA 400 -> 800, MetaWorld 500 -> 1000)
BUDGET_MARGIN = 50    # segment budget = longest successful calibration duration + margin
STUDY_SEED0 = 100000  # study seeds; calibration 800000+, screening 900000+
ARMS = ("control", "plain", "adaptive")


# ---- environment adapters (same interface for ALOHA and MetaWorld) ------------------------------------------
class AlohaAdapter:
    family = "aloha"

    def __init__(self, task: str, device: str):
        from takt.sim import recovery as day1
        from takt.sim.rollout import MILESTONE_KEY, TASKS, TaktSim
        self.day1, self.task = day1, task
        self.sim = TaktSim(task, device=device)
        self.segments = list(TASKS[task]["segments"])
        self.key = MILESTONE_KEY[task]
        self.standard_limit = 400
        self.ext_limit = EXT_FACTOR * self.standard_limit
        self.budgets = json.load(open("runs/budgets.json"))[task]   # Day 1 budgets (same rule: max + 50)

    def reset(self, seed):
        self.sim.reset(seed)
        self.success_t = self.env_success_t = None
        self.g: dict = {}

    @property
    def t(self):
        return self.sim._t

    def at_limit(self):
        return self.sim._t >= self.ext_limit

    def reset_policy(self):
        self.sim.reset_policy()

    def _record(self, rec):
        self.g = rec.gt
        if self.success_t is None and rec.gt.get(self.key[self.segments[-1]]):
            self.success_t = rec.t
        if self.env_success_t is None and rec.env_success:
            self.env_success_t = rec.t

    def policy_step(self):
        self._record(self.sim.step(self.sim.policy_action(self.sim.obs), "policy"))

    def goal(self, seg):
        return bool(self.g.get(self.key[seg]))

    def held(self, k):   # Day 1 regression rule for the ALOHA tasks
        return self.day1.held(self.task, self.segments[k], self.g)

    def checkpoint_pose(self):
        return self.day1.checkpoint_pose(self.sim)

    def move_to(self, target):
        start = np.asarray(self.sim.ep.steps[-1].action, dtype=np.float64) if self.sim.ep.steps else self.sim.qpos14()
        for k in range(1, MOVE_STEPS + HOLD_STEPS + 1):
            if self.at_limit():
                return
            a = start + (target - start) * min(k, MOVE_STEPS) / MOVE_STEPS
            self._record(self.sim.step(a, "recover"))

    def snapshot(self):
        return {"sim": self.sim.snapshot(), "s": self.success_t, "e": self.env_success_t, "g": dict(self.g)}

    def restore(self, s):
        self.sim.restore(s["sim"])
        self.success_t, self.env_success_t, self.g = s["s"], s["e"], dict(s["g"])


class MetaWorldAdapter:
    family = "metaworld"

    def __init__(self, task: str, device: str, segments: list, budgets: dict):
        from takt.sim.metaworld_sim import STANDARD_LIMIT, MWSim
        self.task = task
        self.standard_limit = STANDARD_LIMIT
        self.ext_limit = EXT_FACTOR * STANDARD_LIMIT
        self.sim = MWSim(task, device=device, ext_limit=self.ext_limit)
        self.segments = segments              # from calibration (protocol rule), e.g. ["reach", "grasp", "finish"]
        self.budgets = budgets
        self.env_success_t = None

    def reset(self, seed):
        self.sim.reset(seed)

    @property
    def t(self):
        return self.sim.t

    @property
    def success_t(self):
        return self.sim.success_t

    def at_limit(self):
        return self.sim.at_limit()

    def reset_policy(self):
        self.sim.reset_policy()

    def policy_step(self):
        self.sim.policy_step()

    def goal(self, seg):
        return self.sim.goal(seg)

    def held(self, k):
        """Regression rule (generic): once past a grasp segment, the grasp must keep holding."""
        if "grasp" in self.segments and k > self.segments.index("grasp"):
            return self.sim.goal("grasp")
        return True

    def checkpoint_pose(self):
        return self.sim.checkpoint_pose()

    def move_to(self, target):
        self.sim.move_to(target, MOVE_STEPS, HOLD_STEPS)

    def snapshot(self):
        return self.sim.snapshot()

    def restore(self, s):
        self.sim.restore(s)


# ---- supervisor logic --------------------------------------------------------------------------------------
def run_segment(env, k: int) -> str:
    """Run segment k with the policy. Returns 'ok', 'task_done', 'timeout', 'regress' or 'limit'."""
    seg, final = env.segments[k], k == len(env.segments) - 1
    need = 1 if final else DEBOUNCE
    streak = regress = 0
    for _ in range(env.budgets[seg]):
        if env.at_limit():
            return "limit"
        env.policy_step()
        if env.success_t is not None:
            return "task_done"
        streak = streak + 1 if env.goal(seg) else 0
        if streak >= need:
            return "ok"
        regress = 0 if env.held(k) else regress + 1
        if regress >= REGRESS_STEPS:
            return "regress"
    return "timeout"


def rollback_target(env, i: int, rule: str) -> int:
    """plain: the failed segment. adaptive: earliest segment < i whose goal no longer holds, else i."""
    if rule == "plain":
        return i
    for k in range(i):
        if not env.goal(env.segments[k]):
            return k
    return i


def supervised(env, i: int, cps: list, rule: str) -> dict:
    """Continue from a failure of segment i under `rule`. cps[k] = checkpoint pose at the start of segment k."""
    retries: dict = {}
    rescued = False
    rollbacks = []
    k = i
    while True:
        # handle the failure of segment k
        if retries.get(k, 0) >= MAX_RETRIES:
            return {"outcome": "hold_safe", "rescued": rescued, "rollbacks": rollbacks}
        retries[k] = retries.get(k, 0) + 1
        j = rollback_target(env, k, rule)
        rollbacks.append([k, j])
        env.move_to(cps[j])
        env.reset_policy()
        if env.success_t is not None:
            return {"outcome": "complete", "rescued": True, "rollbacks": rollbacks}
        k = j
        while k < len(env.segments):
            r = run_segment(env, k)
            if r == "task_done":
                return {"outcome": "complete", "rescued": True, "rollbacks": rollbacks}
            if r == "limit":
                return {"outcome": "limit", "rescued": rescued, "rollbacks": rollbacks}
            if r == "ok":
                if k == i:
                    rescued = True
                k += 1
                if k < len(env.segments):
                    cps[k] = env.checkpoint_pose()
                continue
            break   # failure of segment k -> outer loop
        else:
            return {"outcome": "complete", "rescued": True, "rollbacks": rollbacks}


def control(env, i: int) -> dict:
    env.reset_policy()
    seg = env.segments[i]
    rescued = False
    while not env.at_limit() and env.success_t is None:
        env.policy_step()
        rescued = rescued or env.goal(seg)
    done = env.success_t is not None
    return {"outcome": "complete" if done else "limit", "rescued": rescued or done, "rollbacks": []}


def episode(env, seed: int) -> dict:
    t0 = time.time()
    env.reset(seed)
    cps = [env.checkpoint_pose()] + [None] * (len(env.segments) - 1)
    rec = {"seed": seed, "segments": env.segments}
    k = 0
    while k < len(env.segments):
        r = run_segment(env, k)
        if r in ("ok", "task_done"):
            if r == "task_done":
                break
            k += 1
            if k < len(env.segments):
                cps[k] = env.checkpoint_pose()
            continue
        # ---- first failure: branch into the three paired arms ----
        rec["fail_seg"] = env.segments[k]
        rec["fail_mode"] = r
        rec["fail_t"] = env.t
        rec["lost_at_failure"] = [s for s in env.segments[:k] if not env.goal(s)]
        snap = env.snapshot()
        rec["arms"] = {}
        for arm in ARMS:
            env.restore(snap)
            out = control(env, k) if arm == "control" else supervised(env, k, list(cps), arm)
            out.update({"success_t": env.success_t, "env_success_t": env.env_success_t, "end_t": env.t,
                        "complete_std": env.success_t is not None and env.success_t <= env.standard_limit})
            rec["arms"][arm] = out
        rec["wall_s"] = round(time.time() - t0, 2)
        return rec
    # no failure: every arm is identical (the supervisor never acts)
    rec["fail_seg"] = None
    rec["success_t"] = env.success_t
    rec["env_success_t"] = env.env_success_t
    rec["complete_std"] = env.success_t is not None and env.success_t <= env.standard_limit
    rec["wall_s"] = round(time.time() - t0, 2)
    return rec


def make_env(spec: str, device: str):
    family, task = spec.split(":", 1)
    if family == "aloha":
        return AlohaAdapter(task, device)
    cal = json.load(open("experiments/goal03_calibration.json"))[task]
    return MetaWorldAdapter(task, device, cal["segments"], cal["budgets"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, help="aloha:insertion | aloha:transfer_cube | metaworld:<task>-v3")
    ap.add_argument("--episodes", type=int, required=True)
    ap.add_argument("--seed0", type=int, default=STUDY_SEED0)
    ap.add_argument("--shard", default="0/1", help="i/n: this worker takes every n-th seed starting at i")
    ap.add_argument("--device", default="mps")
    ap.add_argument("--out", default="runs/goal03/study")
    a = ap.parse_args()
    si, sn = (int(x) for x in a.shard.split("/"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    name = a.task.split(":", 1)[1]
    f = out / f"{name}.s{si}of{sn}.jsonl"
    done = set()
    for g in out.glob(f"{name}.s*.jsonl"):          # skip seeds finished by any shard
        done |= {json.loads(line)["seed"] for line in g.open() if line.strip()}
    todo = [a.seed0 + n for n in range(a.episodes) if n % sn == si and a.seed0 + n not in done]
    if not todo:
        print("nothing to do", flush=True)
        return
    env = make_env(a.task, a.device)
    with f.open("a") as fh:
        for seed in todo:
            rec = episode(env, seed)
            rec["task"] = a.task
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            print(json.dumps({k: rec.get(k) for k in ("task", "seed", "fail_seg", "wall_s")}), flush=True)


if __name__ == "__main__":
    main()
