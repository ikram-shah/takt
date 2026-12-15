# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""Takt's own rollout loop for the LeRobot ALOHA sim tasks.

Per control step (50 Hz) it records: joint state (14-D agent_pos), the action sent, sim time,
the env's own reward / success flag, and ground-truth task signals computed directly from MuJoCo
state (contacts + object poses), independent of the env's reward function.

Observation -> policy path mirrors lerobot-eval (lerobot 0.7.0): canonical_observation ->
prepare_canonical_observation -> env/policy preprocessors -> select_action -> postprocessors.
We drive the raw gym_aloha AlohaEnv (no TimeLimit / vector-env wrappers) so the supervisor can
run past 400 steps and move the arms between segments without the env resetting under us.

CLI (ground-truth check):
  MUJOCO_GL=glfw python -m takt.sim.rollout --task insertion --episodes 20 --out runs/gt_insertion
"""

from __future__ import annotations

import argparse
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

os.environ.setdefault("MUJOCO_GL", "glfw")

import gymnasium as gym  # noqa: E402
import gym_aloha  # noqa: E402,F401  (registers envs)
import numpy as np  # noqa: E402
import psutil  # noqa: E402
import torch  # noqa: E402
from gym_aloha.tasks import sim as aloha_sim  # noqa: E402

TASKS = {
    "insertion": dict(gym_id="gym_aloha/AlohaInsertion-v0", env_task="AlohaInsertion-v0",
                      policy="lerobot/act_aloha_sim_insertion_human",
                      segments=("grasp", "lift", "insert")),
    "transfer_cube": dict(gym_id="gym_aloha/AlohaTransferCube-v0", env_task="AlohaTransferCube-v0",
                          policy="lerobot/act_aloha_sim_transfer_cube_human",
                          segments=("grasp", "lift", "handover")),
}
EPISODE_STEPS = 400  # env default episode_length used by lerobot-eval for aloha
LIFT_DZ = 0.02       # object counts as lifted when >2 cm above its settled rest height


# --------------------------------------------------------------------------------------------
# Rendering: gym_aloha renders 3 cameras every step but the policy only uses "top".
# Render only "top" (no effect on physics) -> ~3x cheaper steps. Also keep a frame for videos.
# --------------------------------------------------------------------------------------------
def _get_observation_top_only(self, physics):
    import collections
    obs = collections.OrderedDict()
    obs["qpos"] = self.get_qpos(physics)
    obs["qvel"] = self.get_qvel(physics)
    obs["env_state"] = self.get_env_state(physics)
    obs["images"] = {"top": physics.render(height=480, width=640, camera_id="top")}
    return obs


aloha_sim.BimanualViperXTask.get_observation = _get_observation_top_only


# --------------------------------------------------------------------------------------------
# Ground truth from MuJoCo state
# --------------------------------------------------------------------------------------------
class GroundTruth:
    """Computes task signals from physics contacts and object poses (not from env reward)."""

    def __init__(self, physics, task: str):
        m = physics.model
        self.task = task
        gid = lambda n: m.name2id(n, "geom")  # noqa: E731
        self.left_fingers = {gid(f"vx300s_left/10_{s}_gripper_finger") for s in ("left", "right")}
        self.right_fingers = {gid(f"vx300s_right/10_{s}_gripper_finger") for s in ("left", "right")}
        self.table = gid("table")
        if task == "insertion":
            self.peg = {gid("red_peg")}
            self.socket = {gid(f"socket-{i}") for i in range(1, 5)} | {gid("pin")}
            self.peg_body = m.name2id("peg", "body")
            self.socket_body = m.name2id("socket", "body")
        else:
            self.box = {gid("red_box")}
            self.box_body = m.name2id("box", "body")
        self.rest_z: dict[str, float] = {}

    def _contacts(self, physics):
        d = physics.data
        return {(int(d.contact[i].geom1), int(d.contact[i].geom2)) for i in range(d.ncon)}

    @staticmethod
    def _touch(pairs, a: set, b: set) -> bool:
        return any((g1 in a and g2 in b) or (g1 in b and g2 in a) for g1, g2 in pairs)

    def set_rest(self, physics):
        """Record settled object heights (call once objects have dropped onto the table)."""
        if self.task == "insertion":
            self.rest_z = {"peg": float(physics.data.xpos[self.peg_body][2]),
                           "socket": float(physics.data.xpos[self.socket_body][2])}
        else:
            self.rest_z = {"box": float(physics.data.xpos[self.box_body][2])}

    def signals(self, physics) -> dict:
        c = self._contacts(physics)
        tab = {self.table}
        if self.task == "insertion":
            r_peg = self._touch(c, self.right_fingers, self.peg)
            l_sock = self._touch(c, self.left_fingers, self.socket)
            pz = float(physics.data.xpos[self.peg_body][2])
            sz = float(physics.data.xpos[self.socket_body][2])
            peg_lift = pz - self.rest_z.get("peg", pz) > LIFT_DZ
            sock_lift = sz - self.rest_z.get("socket", sz) > LIFT_DZ
            # Geometry (from the MJCF): socket = tube along its local x, half-length 6 cm, inner
            # half-width 1.8 cm, with a pin (half-length 4 cm) at its centre; peg = bar of half-length
            # 6 cm. v1 tested the peg *centre* and missed tilted pegs (see experiments notes); v2 tests the
            # peg's leading TIP: tip inside the bore (|x| < 6 cm, radial < 1.8 cm) = peg in socket;
            # tip reaching the pin face (|x| <= 4 cm + 5 mm contact tolerance) = inserted.
            Rs = physics.data.xmat[self.socket_body].reshape(3, 3)
            Rp = physics.data.xmat[self.peg_body].reshape(3, 3)
            ps = physics.data.xpos[self.socket_body]
            pp = physics.data.xpos[self.peg_body]
            ends = [Rs.T @ (pp + sgn * 0.06 * Rp[:, 0] - ps) for sgn in (1.0, -1.0)]
            tip = min(ends, key=lambda e: abs(float(e[0])))
            radial = float(np.hypot(tip[1], tip[2]))
            align = abs(float(Rs[:, 0] @ Rp[:, 0]))
            in_bore = abs(float(tip[0])) < 0.06 and radial < 0.018
            inserted = in_bore and abs(float(tip[0])) <= 0.045
            rel = tip
            return {
                "right_grasp_peg": r_peg, "left_grasp_socket": l_sock,
                "both_grasped": r_peg and l_sock,
                "peg_lifted": peg_lift and not self._touch(c, self.peg, tab),
                "socket_lifted": sock_lift and not self._touch(c, self.socket, tab),
                "both_lifted": (r_peg and l_sock and peg_lift and sock_lift
                                and not self._touch(c, self.peg, tab) and not self._touch(c, self.socket, tab)),
                "peg_in_socket": in_bore,
                "peg_inserted_to_pin": inserted,
                "peg_touch_socket": self._touch(c, self.peg, self.socket),
                "insert_axial": float(abs(rel[0])), "insert_radial": radial, "insert_align": align,
                "peg_z": pz, "socket_z": sz,
                "success_gt": inserted,
            }
        r = self._touch(c, self.right_fingers, self.box)
        lft = self._touch(c, self.left_fingers, self.box)
        bz = float(physics.data.xpos[self.box_body][2])
        lifted = bz - self.rest_z.get("box", bz) > LIFT_DZ
        off_table = bz - self.rest_z.get("box", bz) > 0.01
        return {
            "right_grasp": r, "left_grasp": lft,
            "grasped": r,
            "lifted": r and lifted and not self._touch(c, self.box, tab),
            "handed_over": lft and not r and off_table,
            "box_z": bz, "box_dz": bz - self.rest_z.get("box", bz),
            # success: left gripper holds the box and the box is clear of the table (by height).
            "success_gt": lft and off_table,
        }


# Milestone (segment goal) per task, read from the ground-truth signals.
MILESTONE_KEY = {
    "insertion": {"grasp": "both_grasped", "lift": "both_lifted", "insert": "success_gt"},
    "transfer_cube": {"grasp": "grasped", "lift": "lifted", "handover": "success_gt"},
}


# --------------------------------------------------------------------------------------------
# Policy + env wrapper
# --------------------------------------------------------------------------------------------
@dataclass
class StepRec:
    t: int
    sim_time: float
    qpos: list
    action: list
    reward: float
    env_success: bool
    gt: dict
    phase: str = "policy"


@dataclass
class Episode:
    task: str
    seed: int
    steps: list = field(default_factory=list)
    frames: list = field(default_factory=list)


class TaktSim:
    def __init__(self, task: str, device: str = "mps", keep_frames: bool = False):
        from lerobot.configs.policies import PreTrainedConfig
        from lerobot.envs.configs import AlohaEnvConfig
        from lerobot.envs.factory import make_env_pre_post_processors
        from lerobot.policies import make_policy, make_pre_post_processors

        spec = TASKS[task]
        self.task, self.spec, self.keep_frames = task, spec, keep_frames
        self.device = device
        pcfg = PreTrainedConfig.from_pretrained(spec["policy"])
        pcfg.pretrained_path = spec["policy"]
        pcfg.device = device
        env_cfg = AlohaEnvConfig(task=spec["env_task"])
        self.policy = make_policy(cfg=pcfg, env_cfg=env_cfg)
        self.policy.eval()
        self.pre, self.post = make_pre_post_processors(
            policy_cfg=pcfg, pretrained_path=spec["policy"],
            preprocessor_overrides={"device_processor": {"device": device},
                                    "rename_observations_processor": {"rename_map": {}}})
        self.env_pre, self.env_post = make_env_pre_post_processors(env_cfg=env_cfg, policy_cfg=pcfg)
        self.env = gym.make(spec["gym_id"], obs_type="pixels_agent_pos", render_mode="rgb_array").unwrapped
        self.physics = self.env._env.physics
        self.gt = GroundTruth(self.physics, task)
        self.obs = None
        self.ep: Episode | None = None

    # -- policy --------------------------------------------------------------------------------
    def reset_policy(self):
        self.policy.reset()
        self.pre.reset()
        self.post.reset()

    @torch.no_grad()
    def policy_action(self, obs) -> np.ndarray:
        from lerobot.envs.utils import prepare_canonical_observation
        from lerobot.processor import policy_output_to_transition, transition_to_policy_action
        from lerobot.sim.integrations.utils import canonical_observation
        from lerobot.utils.constants import ACTION

        can = canonical_observation(obs)
        batch = {k: v[None] for k, v in can.items()}
        o = prepare_canonical_observation(batch)
        o["task"] = [""]
        o = self.env_pre(o)
        o = self.pre(o)
        with torch.inference_mode():
            a = transition_to_policy_action(policy_output_to_transition(self.policy.select_action(o)))
        a = self.post(a)
        a = self.env_post({ACTION: a})[ACTION]
        return a.to("cpu").numpy()[0]

    # -- env -----------------------------------------------------------------------------------
    def reset(self, seed: int):
        self.reset_policy()
        self.obs, _ = self.env.reset(seed=seed)
        self.ep = Episode(task=self.task, seed=seed)
        self._t = 0
        self._rest_set = False

    def step(self, action: np.ndarray, phase: str = "policy") -> StepRec:
        self.obs, reward, terminated, _, info = self.env.step(np.asarray(action, dtype=np.float64))
        self._t += 1
        if not self._rest_set and self._t == 10:  # objects spawn at z=0.05 and settle within ~10 steps
            self.gt.set_rest(self.physics)
            self._rest_set = True
        sig = self.gt.signals(self.physics) if self._rest_set else {}
        rec = StepRec(t=self._t, sim_time=float(self.physics.data.time), qpos=self.obs["agent_pos"].tolist(),
                      action=np.asarray(action).tolist(), reward=float(reward),
                      env_success=bool(info["is_success"]), gt=sig, phase=phase)
        self.ep.steps.append(rec)
        if self.keep_frames:
            self.ep.frames.append(self.obs["pixels"]["top"])
        return rec

    def policy_step(self) -> StepRec:
        return self.step(self.policy_action(self.obs), "policy")

    def qpos14(self) -> np.ndarray:
        return np.asarray(self.obs["agent_pos"], dtype=np.float64)

    # -- full sim snapshot (used for the paired no-recovery control) ----------------------------
    def snapshot(self) -> dict:
        d = self.physics.data
        return {"qpos": d.qpos.copy(), "qvel": d.qvel.copy(), "act": d.act.copy(), "ctrl": d.ctrl.copy(),
                "time": float(d.time), "warm": d.qacc_warmstart.copy(), "t": self._t,
                "obs": {"pixels": {"top": self.obs["pixels"]["top"].copy()},
                        "agent_pos": self.obs["agent_pos"].copy()},
                "n_steps": len(self.ep.steps), "n_frames": len(self.ep.frames)}

    def restore(self, s: dict):
        d = self.physics.data
        d.qpos[:] = s["qpos"]; d.qvel[:] = s["qvel"]; d.act[:] = s["act"]; d.ctrl[:] = s["ctrl"]  # noqa: E702
        d.time = s["time"]; d.qacc_warmstart[:] = s["warm"]  # noqa: E702
        self.physics.forward()
        self.obs = {"pixels": {"top": s["obs"]["pixels"]["top"].copy()}, "agent_pos": s["obs"]["agent_pos"].copy()}
        self._t = s["t"]
        del self.ep.steps[s["n_steps"]:]
        del self.ep.frames[s["n_frames"]:]


def peak_rss_mb() -> float:
    import resource
    # macOS ru_maxrss is in bytes
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20


def run_plain_episode(sim: TaktSim, seed: int, steps: int = EPISODE_STEPS) -> dict:
    """Run one episode for a fixed horizon (does not stop at success, to see GT after success too)."""
    sim.reset(seed)
    t0 = time.time()
    for _ in range(steps):
        sim.policy_step()
    wall = time.time() - t0
    recs = sim.ep.steps
    env_succ = any(r.env_success for r in recs)
    gt_succ = any(r.gt.get("success_gt", False) for r in recs)
    first = lambda f: next((r.t for r in recs if f(r)), None)  # noqa: E731
    out = {
        "seed": seed, "env_success": env_succ, "gt_success": gt_succ, "match": env_succ == gt_succ,
        "env_success_step": first(lambda r: r.env_success),
        "gt_success_step": first(lambda r: r.gt.get("success_gt", False)),
        "max_reward": max(r.reward for r in recs), "wall_s": wall, "sim_s": recs[-1].sim_time,
    }
    for seg, key in MILESTONE_KEY[sim.task].items():
        out[f"first_{seg}_step"] = first(lambda r, k=key: r.gt.get(k, False))
    return out


def dump_episode(ep: Episode, path: Path):
    with open(path, "w") as f:
        for r in ep.steps:
            f.write(json.dumps(r.__dict__) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=list(TASKS), required=True)
    ap.add_argument("--episodes", type=int, default=20)
    ap.add_argument("--seed0", type=int, default=1000)  # lerobot-eval default start seed
    ap.add_argument("--device", default="mps")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t_load = time.time()
    sim = TaktSim(args.task, device=args.device)
    load_s = time.time() - t_load
    rows = []
    for i in range(args.episodes):
        r = run_plain_episode(sim, args.seed0 + i)
        dump_episode(sim.ep, out / f"ep_{r['seed']}.jsonl")
        rows.append(r)
        print(json.dumps(r), flush=True)
    summary = {
        "task": args.task, "device": args.device, "mujoco_gl": os.environ.get("MUJOCO_GL"),
        "episodes": len(rows), "env_successes": sum(r["env_success"] for r in rows),
        "gt_successes": sum(r["gt_success"] for r in rows), "matches": sum(r["match"] for r in rows),
        "mean_wall_s_per_episode": float(np.mean([r["wall_s"] for r in rows])),
        "policy_load_s": load_s, "peak_rss_mb": peak_rss_mb(), "rows": rows,
    }
    json.dump(summary, open(out / "summary.json", "w"), indent=2)
    print("SUMMARY", json.dumps({k: v for k, v in summary.items() if k != "rows"}))


if __name__ == "__main__":
    main()
