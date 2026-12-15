# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""Step-4 recovery experiment: segment-level supervision of an ACT policy in ALOHA sim.

Per episode the task is cut into segments at checkpoints (insertion: grasp, lift, insert;
transfer_cube: grasp, lift, handover). A checkpoint is the 14-D joint pose (arms + grippers) at the
moment the previous segment's goal was confirmed by MuJoCo ground truth (episode start for segment 1).

A segment FAILS when its goal is not reached within its step budget, or when a regression is held
for REGRESS_STEPS (the object is no longer held / dropped). On a first-attempt failure:

  1. snapshot the full MuJoCo state;
  2. RECOVERY arm: drive the arms back to the checkpoint pose with ordinary position commands
     (linear joint interpolation over MOVE_STEPS, then HOLD_STEPS) - objects are NOT reset or moved by
     us, they stay wherever they are - clear the policy's action queue, rerun the segment (same budget).
     Half of the retries (alternating) add Gaussian noise to the target arm joints;
  3. CONTROL arm (paired, same failure state): restore the snapshot, clear the action queue, and let
     the policy keep running for the same number of steps (MOVE+HOLD+budget) with no move-back;
  4. the episode continues from the RECOVERY arm's end state. One retry per segment; if the retry fails
     the episode stops (supervisor would hold safe).

CLI: MUJOCO_GL=glfw python -m takt.sim.recovery --task insertion --episodes 120 --budgets runs/budgets.json --out runs/rec_insertion
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from takt.sim.rollout import MILESTONE_KEY, TASKS, TaktSim, dump_episode, peak_rss_mb

MOVE_STEPS = 50     # 1.0 s at 50 Hz to move back to the checkpoint pose
HOLD_STEPS = 10     # 0.2 s settle at the checkpoint
REGRESS_STEPS = 25  # 0.5 s of continuous regression = segment failed
DEBOUNCE = 3        # goal must hold for 3 consecutive steps (final segment: 1, like the env flag)
NOISE_STD = 0.03    # rad, on the 12 arm joints (not grippers), on every other retry
MAX_TOTAL_STEPS = 1600
POST_SUCCESS_STEPS = 25

ARM_IDX = [i for i in range(14) if i not in (6, 13)]


def held(task: str, seg: str, g: dict) -> bool:
    """Regression signal: is the progress from earlier segments still in place?"""
    if task == "insertion":
        return g["both_grasped"] if seg in ("lift", "insert") else True
    if seg == "lift":
        return g["right_grasp"]
    if seg == "handover":  # box held by either gripper and off the table
        return g["right_grasp"] or g["left_grasp"] or g["box_dz"] > 0.01
    return True


def failure_mode(task: str, seg: str, seen: set, regressed: bool) -> str:
    if regressed:
        return "dropped" if (task, seg) == ("transfer_cube", "handover") else "lost_grasp"
    if task == "insertion":
        if seg == "grasp":
            if "both_grasped" in seen:
                return "both_touched_not_held"
            if "right_grasp_peg" in seen and "left_grasp_socket" in seen:
                return "both_touched_not_together"
            if "right_grasp_peg" in seen:
                return "right_only"
            if "left_grasp_socket" in seen:
                return "left_only"
            return "no_contact"
        if seg == "lift":
            if "peg_lifted" in seen or "socket_lifted" in seen:
                return "partly_lifted"
            return "not_lifted"
        return "contact_not_inserted" if "peg_touch_socket" in seen else "no_peg_socket_contact"
    if seg == "grasp":
        return "touched_not_held" if "right_grasp" in seen else "no_contact"
    if seg == "lift":
        return "not_lifted"
    return "left_touched_not_held" if "left_grasp" in seen else "left_never_touched"


TRACK = {"insertion": ["right_grasp_peg", "left_grasp_socket", "both_grasped", "peg_lifted", "socket_lifted",
                       "peg_touch_socket"],
         "transfer_cube": ["right_grasp", "left_grasp"]}


def checkpoint_pose(sim: TaktSim) -> np.ndarray:
    """Last good pose: measured arm joints + last COMMANDED gripper (the measured gripper opening is wider
    than the command while squeezing an object; commanding it would release the grip)."""
    pose = sim.qpos14().copy()
    if sim.ep.steps:
        a = np.asarray(sim.ep.steps[-1].action, dtype=np.float64)
        pose[[6, 13]] = a[[6, 13]]
    return pose


def run_segment(sim: TaktSim, seg: str, budget: int, final: bool, phase: str) -> dict:
    key = MILESTONE_KEY[sim.task][seg]
    need = 1 if final else DEBOUNCE
    streak = regress = 0
    seen: set = set()
    for n in range(1, budget + 1):
        g = sim.step(sim.policy_action(sim.obs), phase).gt
        seen |= {k for k in TRACK[sim.task] if g.get(k)}
        streak = streak + 1 if g.get(key) else 0
        if streak >= need:
            return {"ok": True, "steps": n, "mode": None}
        regress = 0 if held(sim.task, seg, g) else regress + 1
        if regress >= REGRESS_STEPS:
            return {"ok": False, "steps": n, "mode": failure_mode(sim.task, seg, seen, True)}
        if sim._t >= MAX_TOTAL_STEPS:
            break
    return {"ok": False, "steps": n, "mode": failure_mode(sim.task, seg, seen, False)}


def move_to(sim: TaktSim, target: np.ndarray, phase: str):
    start = np.asarray(sim.ep.steps[-1].action, dtype=np.float64) if sim.ep.steps else sim.qpos14()
    for k in range(1, MOVE_STEPS + 1):
        sim.step(start + (target - start) * k / MOVE_STEPS, phase)
    for _ in range(HOLD_STEPS):
        sim.step(target, phase)


def rollback_index(sim: TaktSim, i: int) -> int:
    """ADAPTIVE variant: index of the earliest segment whose precondition no longer holds.
    Segment k's precondition = milestones of segments < k still true now (e.g. object still grasped)."""
    segs = TASKS[sim.task]["segments"]
    g = sim.ep.steps[-1].gt
    j = 0
    while j < i and g.get(MILESTONE_KEY[sim.task][segs[j]]):
        j += 1
    return j


def run_episode(sim: TaktSim, seed: int, budgets: dict, retry_counter: list, rng: np.random.Generator,
                adaptive: bool = False) -> dict:
    sim.reset(seed)
    segs = TASKS[sim.task]["segments"]
    checkpoint = sim.qpos14().copy()
    cps = []  # checkpoint pose at the start of each segment
    ep = {"seed": seed, "segments": [], "env_success_within_400": False}
    t0 = time.time()
    for i, seg in enumerate(segs):
        final = i == len(segs) - 1
        seg_start_t = sim._t
        cps.append(checkpoint.copy())
        first = run_segment(sim, seg, budgets[seg], final, f"{seg}:try1")
        rec = {"segment": seg, "start_step": seg_start_t, "try1": first}
        if not first["ok"]:
            snap = sim.snapshot()
            noisy = retry_counter[0] % 2 == 1
            retry_counter[0] += 1
            j = rollback_index(sim, i) if adaptive else i
            target = cps[j].copy()
            if noisy:
                target[ARM_IDX] += rng.normal(0.0, NOISE_STD, size=len(ARM_IDX))
            # CONTROL: same failure state, no move-back, same extra step budget
            sim.reset_policy()
            ctrl = run_segment(sim, seg, MOVE_STEPS + HOLD_STEPS + budgets[seg], final, f"{seg}:control")
            sim.restore(snap)
            # RECOVERY
            pose_err_before = float(np.abs(sim.qpos14()[ARM_IDX] - checkpoint[ARM_IDX]).max())
            move_to(sim, target, f"{seg}:recover")
            pose_err_after = float(np.abs(sim.qpos14()[ARM_IDX] - target[ARM_IDX]).max())
            held_after_move = bool(held(sim.task, seg, sim.ep.steps[-1].gt))
            sim.reset_policy()
            if j == i:
                second = run_segment(sim, seg, budgets[seg], final, f"{seg}:try2")
            else:  # adaptive: redo earlier segments whose result was lost, then the failed one
                second = {"ok": True, "steps": 0, "mode": None}
                for k in range(j, i + 1):
                    r = run_segment(sim, segs[k], budgets[segs[k]], k == len(segs) - 1, f"{segs[k]}:try2")
                    second["steps"] += r["steps"]
                    if not r["ok"]:
                        second = {"ok": False, "steps": second["steps"],
                                  "mode": r["mode"] if k == i else f"redo_{segs[k]}_{r['mode']}"}
                        break
            rec.update({"rollback_to": segs[j], "noise": noisy, "noise_std": NOISE_STD if noisy else 0.0, "try2": second,
                        "same_mode": (not second["ok"]) and second["mode"] == first["mode"],
                        "control": ctrl, "pose_err_before_rad": pose_err_before,
                        "pose_err_after_rad": pose_err_after,
                        "precondition_held_after_move": held_after_move})
            ep["segments"].append(rec)
            if not second["ok"]:
                ep["outcome"] = f"hold_safe_after_{seg}"
                break
        else:
            ep["segments"].append(rec)
        checkpoint = checkpoint_pose(sim)
    else:
        ep["outcome"] = "task_success"
        for _ in range(POST_SUCCESS_STEPS):  # let the env's own flag (pin / handover contact) register
            sim.step(sim.policy_action(sim.obs), "post_success")
    ep["total_steps"] = sim._t
    ep["env_success_any"] = any(r.env_success for r in sim.ep.steps)
    ep["env_success_within_400"] = any(r.env_success for r in sim.ep.steps if r.t <= 400)
    ep["wall_s"] = time.time() - t0
    return ep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=list(TASKS), required=True)
    ap.add_argument("--episodes", type=int, default=100)
    ap.add_argument("--seed0", type=int, default=5000)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--budgets", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--adaptive", action="store_true", help="roll back to the segment whose precondition was lost")
    ap.add_argument("--dump", type=int, default=5, help="write per-step jsonl for the first N episodes")
    args = ap.parse_args()
    budgets = json.load(open(args.budgets))[args.task]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sim = TaktSim(args.task, device=args.device)
    rng = np.random.default_rng(args.seed0)
    counter = [0]
    with open(out / "episodes.jsonl", "w") as f:
        for i in range(args.episodes):
            ep = run_episode(sim, args.seed0 + i, budgets, counter, rng, adaptive=args.adaptive)
            f.write(json.dumps(ep) + "\n")
            f.flush()
            if i < args.dump:
                dump_episode(sim.ep, out / f"steps_{ep['seed']}.jsonl")
            print(json.dumps({k: ep[k] for k in ("seed", "outcome", "total_steps", "wall_s")}), flush=True)
    json.dump({"task": args.task, "device": args.device, "budgets": budgets, "peak_rss_mb": peak_rss_mb(),
               "params": {"MOVE_STEPS": MOVE_STEPS, "HOLD_STEPS": HOLD_STEPS, "REGRESS_STEPS": REGRESS_STEPS,
                          "DEBOUNCE": DEBOUNCE, "NOISE_STD": NOISE_STD, "MAX_TOTAL_STEPS": MAX_TOTAL_STEPS,
                          "POST_SUCCESS_STEPS": POST_SUCCESS_STEPS, "adaptive": args.adaptive}},
              open(out / "meta.json", "w"), indent=2)


if __name__ == "__main__":
    main()
