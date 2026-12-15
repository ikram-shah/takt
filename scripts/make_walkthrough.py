# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""Evidence/walkthrough: replay recovery episodes with frames kept, burn in what the supervisor sees
and decides, and write a small MP4 (<5 MB) plus key-frame PNGs to docs/evidence/.

Usage: MUJOCO_GL=glfw python scripts/make_walkthrough.py --task insertion --seeds 5003 5007 --budgets runs/budgets.json
Pick seeds from runs/rec_*/episodes.jsonl (an episode with a failure that recovered is most useful).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from takt.sim import recovery  # noqa: E402
from takt.sim.rollout import MILESTONE_KEY, TaktSim  # noqa: E402

OUT = Path("docs/evidence")


def decision_for(phase: str) -> tuple[str, tuple]:
    seg, _, kind = phase.partition(":")
    if kind == "recover":
        return f"RECOVER: {seg} failed -> arms back to last good pose", (0, 140, 255)
    if kind == "try2":
        return f"RETRY {seg} from checkpoint", (0, 200, 255)
    if kind == "control":
        return f"(control arm, discarded) {seg}", (160, 160, 160)
    return f"RUN {seg}", (255, 255, 255)


def annotate(frame, rec, task, seed, banner, env_any=False):
    img = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR).copy()
    h, w = img.shape[:2]
    cv2.rectangle(img, (0, 0), (w, 62), (0, 0, 0), -1)
    text, col = decision_for(rec.phase)
    if banner:
        text, col = banner
    cv2.putText(img, f"Takt | {task} seed {seed} | step {rec.t}  sim {rec.sim_time:5.2f}s", (8, 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(img, text, (8, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2, cv2.LINE_AA)
    y = h - 10
    keys = list(MILESTONE_KEY[task].values())
    for k in reversed(keys + ["success_gt"] if "success_gt" not in keys else keys):
        v = bool(rec.gt.get(k, False))
        cv2.putText(img, f"{k}: {'YES' if v else 'no'}", (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                    (0, 220, 0) if v else (0, 0, 230), 2, cv2.LINE_AA)
        y -= 22
    cv2.putText(img, f"env reward {rec.reward:.0f}  env success so far: {env_any}", (w - 330, h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--seeds", type=int, nargs="+", required=True)
    ap.add_argument("--budgets", required=True)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--name", default=None)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    budgets = json.load(open(args.budgets))[args.task]
    sim = TaktSim(args.task, device=args.device, keep_frames=True)
    name = args.name or f"walkthrough_{args.task}"
    raw = OUT / f"{name}_raw"
    raw.mkdir(exist_ok=True)
    for f in raw.glob("*.png"):
        f.unlink()
    n = 0
    summaries = []
    for seed in args.seeds:
        ep = recovery.run_episode(sim, seed, budgets, [0], np.random.default_rng(seed))
        summaries.append(ep)
        # commit markers: steps where a segment goal was first confirmed
        seg_end = {}
        for s in ep["segments"]:
            for tk in ("try1", "try2"):
                if s.get(tk, {}).get("ok"):
                    seg_end[s["segment"]] = True
        prev_phase = None
        n_keys = 0
        env_any = False
        commit_until, commit_seg = -1, ""
        for i, (rec, fr) in enumerate(zip(sim.ep.steps, sim.ep.frames)):
            if rec.phase != prev_phase and n_keys < 8 and i > 0:
                # key frame: last frame of the previous phase (the moment the supervisor decided)
                kimg = annotate(sim.ep.frames[i - 1], sim.ep.steps[i - 1], args.task, seed, None)
                cv2.imwrite(str(OUT / f"{name}_s{seed}_{n_keys:02d}_{prev_phase.replace(':', '-')}.png"), kimg)
                n_keys += 1
            if prev_phase is not None and rec.phase != prev_phase and prev_phase.split(":")[1] in ("try1", "try2") \
                    and not rec.phase.endswith((":recover", ":control")):
                commit_until, commit_seg = i + 40, prev_phase.split(":")[0]
            prev_phase = rec.phase
            env_any = env_any or rec.env_success
            if i % 2:  # 25 fps
                continue
            banner = None
            if i < commit_until:
                banner = (f"COMMIT {commit_seg}: goal confirmed, checkpoint saved", (0, 220, 0))
            if i >= len(sim.ep.steps) - 2:
                o = ep["outcome"]
                banner = ("TASK SUCCESS - all segments committed", (0, 220, 0)) if o == "task_success" \
                    else (f"HOLD SAFE ({o})", (0, 0, 255))
            img = annotate(fr, rec, args.task, seed, banner, env_any)
            cv2.imwrite(str(raw / f"{n:05d}.png"), cv2.resize(img, (480, 360)))
            n += 1
        cv2.imwrite(str(OUT / f"{name}_s{seed}_{n_keys:02d}_outcome.png"), img)
        for _ in range(25):  # 1 s freeze on the outcome
            cv2.imwrite(str(raw / f"{n:05d}.png"), cv2.resize(img, (480, 360)))
            n += 1
    mp4 = OUT / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "25", "-i", str(raw / "%05d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "30", "-preset", "slow", str(mp4)], check=True)
    json.dump(summaries, open(OUT / f"{name}.json", "w"), indent=2)
    print(mp4, mp4.stat().st_size / 2**20, "MB", n, "frames")


if __name__ == "__main__":
    main()
