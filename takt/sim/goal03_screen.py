"""Goal 03 task screening: base SmolVLA policy on candidate MetaWorld tasks, no supervision.

Purpose: apply the pre-declared selection rule (experiments/goal03_protocol.md) — pick tasks where the base
policy both succeeds and fails — and record which per-step signals each task produces (does `grasp_success`
precede `success`?). Seeds 900000+ are screening-only and never reused by the study.
Resumable: one JSON line per episode in runs/goal03/screen/<task>.jsonl; finished seeds are skipped.

  MUJOCO_GL=glfw python -m takt.sim.goal03_screen --tasks pick-place-v3,peg-insert-side-v3 --episodes 10
Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SEED0 = 900000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--episodes", type=int, default=10)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--out", default="runs/goal03/screen")
    a = ap.parse_args()
    from takt.sim.metaworld_sim import STANDARD_LIMIT, MWSim
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for task in a.tasks.split(","):
        f = out / f"{task}.jsonl"
        done = {json.loads(l)["seed"] for l in f.open()} if f.exists() else set()
        todo = [SEED0 + i for i in range(a.episodes) if SEED0 + i not in done]
        if not todo:
            continue
        sim = MWSim(task, device=a.device, ext_limit=STANDARD_LIMIT)
        with f.open("a") as fh:
            for seed in todo:
                sim.reset(seed)
                first: dict = {}
                while not sim.at_limit():
                    fl = sim.policy_step()
                    for k, v in fl.items():
                        if v and k not in first:
                            first[k] = sim.t
                    if fl["finish"]:
                        break
                rec = {"task": task, "seed": seed, "success": sim.success_t is not None, "steps": sim.t, "first": first}
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
                print(json.dumps(rec), flush=True)
        del sim


if __name__ == "__main__":
    main()
