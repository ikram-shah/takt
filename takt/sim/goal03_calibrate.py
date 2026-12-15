"""Goal 03 calibration for MetaWorld tasks (rule fixed in experiments/goal03_protocol.md).

Runs the base policy (no supervision, standard 500-step horizon) on calibration seeds 800000+ and derives,
per task, from the SUCCESSFUL episodes only:
  segments  reach / grasp are included if their signal first fires no later than `success` in >= 80% of
            successful episodes; ordered by median first-fire step; `finish` (= success) is always last.
  budgets   per segment: longest successful duration (first fire of this goal - first fire of the previous)
            + BUDGET_MARGIN steps.
A task needs >= 5 successful calibration episodes, otherwise it is excluded.
Resumable: raw episodes in runs/goal03/calib/<task>.jsonl; summary -> experiments/goal03_calibration.json.
Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from takt.sim.goal03 import BUDGET_MARGIN

SEED0 = 800000
MIN_SUCCESS = 5
INCLUDE_FRAC = 0.8


def derive(rows: list) -> dict:
    succ = [r for r in rows if r["success"]]
    out = {"episodes": len(rows), "successes": len(succ)}
    if len(succ) < MIN_SUCCESS:
        out["excluded"] = f"only {len(succ)} successful calibration episodes (< {MIN_SUCCESS})"
        return out
    segs = []
    for s in ("reach", "grasp"):
        ok = [r for r in succ if s in r["first"] and r["first"][s] <= r["first"]["finish"]]
        if len(ok) >= INCLUDE_FRAC * len(succ):
            segs.append((float(np.median([r["first"][s] for r in ok])), s))
    segments = [s for _, s in sorted(segs)] + ["finish"]
    budgets = {}
    for k, s in enumerate(segments):
        durs = []
        for r in succ:
            f = r["first"]
            if all(x in f for x in segments[: k + 1]):
                durs.append(f[s] - (f[segments[k - 1]] if k else 0))
        budgets[s] = int(max(durs)) + BUDGET_MARGIN
    lengths = [r["first"]["finish"] for r in succ]
    out.update({"segments": segments, "budgets": budgets, "median_success_len": float(np.median(lengths))})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--episodes", type=int, default=40)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--raw", default="runs/goal03/calib")
    ap.add_argument("--summarize-only", action="store_true")
    a = ap.parse_args()
    raw = Path(a.raw)
    raw.mkdir(parents=True, exist_ok=True)
    tasks = a.tasks.split(",")
    if not a.summarize_only:
        from takt.sim.metaworld_sim import STANDARD_LIMIT, MWSim
        for task in tasks:
            f = raw / f"{task}.jsonl"
            done = {json.loads(line)["seed"] for line in f.open()} if f.exists() else set()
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
                    fh.write(json.dumps({"seed": seed, "success": sim.success_t is not None, "first": first}) + "\n")
                    fh.flush()
            del sim
    summary_path = Path("experiments/goal03_calibration.json")
    summary = json.load(open(summary_path)) if summary_path.exists() else {}
    for task in tasks:
        f = raw / f"{task}.jsonl"
        if f.exists():
            summary[task] = derive([json.loads(line) for line in f.open() if line.strip()])
            summary[task]["calibration_seeds"] = f"{SEED0}..{SEED0 + a.episodes - 1}"
    json.dump(summary, open(summary_path, "w"), indent=1, sort_keys=True)
    print(json.dumps({t: summary.get(t) for t in tasks}, indent=1))


if __name__ == "__main__":
    main()
