"""MetaWorld (v3) + SmolVLA wrapper with the same interface the recovery study uses for ALOHA.

Policy: lerobot/smolvla_metaworld (Apache-2.0), trained on MetaWorld MT50. Env: lerobot's MetaworldEnv
(corner2 camera, 480x480, agent_pos = hand xyz + gripper), driven exactly the way lerobot-eval drives it.

Per-step goal signals come from MetaWorld's own `info` (no hand-written geometry):
  reach  = info["near_object"]     grasp = info["grasp_success"]     finish = info["success"]

The checkpoint pose is the hand position (xyz) plus the last commanded gripper value; move-back drives the
hand there with ordinary delta-position actions (no teleporting; objects untouched).
Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""
from __future__ import annotations

import os

os.environ.setdefault("MUJOCO_GL", "glfw")

import numpy as np  # noqa: E402
import torch  # noqa: E402

POLICY = "lerobot/smolvla_metaworld"
STANDARD_LIMIT = 500          # MetaWorld MT1 max_path_length (benchmark horizon)
SIGNAL = {"reach": "near_object", "grasp": "grasp_success", "finish": "success"}


class MWSim:
    family = "metaworld"

    def __init__(self, task: str, device: str = "mps", ext_limit: int = 2 * STANDARD_LIMIT, fast: bool = True):
        from lerobot.configs.policies import PreTrainedConfig
        from lerobot.envs.configs import MetaworldEnvConfig
        from lerobot.envs.factory import make_env_pre_post_processors
        from lerobot.policies import make_policy, make_pre_post_processors
        from lerobot.sim.integrations.metaworld import TASK_DESCRIPTIONS, MetaworldEnv

        self.task = task                      # e.g. "pick-place-v3"
        self.desc = TASK_DESCRIPTIONS[task]
        self.device = device
        self.standard_limit = STANDARD_LIMIT
        self.ext_limit = ext_limit
        pcfg = PreTrainedConfig.from_pretrained(POLICY)
        pcfg.pretrained_path = POLICY
        pcfg.device = device
        env_cfg = MetaworldEnvConfig(task="metaworld-" + task)
        self.policy = make_policy(cfg=pcfg, env_cfg=env_cfg)
        self.policy.eval()
        self.pre, self.post = make_pre_post_processors(
            policy_cfg=pcfg, pretrained_path=POLICY, preprocessor_overrides={"device_processor": {"device": device}})
        self.env_pre, self.env_post = make_env_pre_post_processors(env_cfg=env_cfg, policy_cfg=pcfg)
        self.env = MetaworldEnv("metaworld-" + task, obs_type="pixels_agent_pos")
        self.obs = None
        self.t = 0
        self.last_action = np.zeros(4)
        self.flags: dict = {}
        self.success_t: int | None = None    # first step with info["success"]
        # fast=True: render the camera only when the policy actually reads an observation (its action queue is
        # empty). SmolVLA keeps no observation history (n_obs_steps == 1) and pops queued actions without
        # looking at the observation, so this is behaviour-identical (checked: identical action sequences).
        self.fast = fast and getattr(pcfg, "n_obs_steps", 1) == 1
        self._stale = False

    # -- policy ----------------------------------------------------------------------------------
    def reset_policy(self):
        self.policy.reset()
        self.pre.reset()
        self.post.reset()

    def _render(self):
        img = self.env._env.render()
        if self.env.camera_name == "corner2":   # same correction as lerobot's MetaworldEnv
            img = np.flip(img, (0, 1))
        self.obs = {"pixels": img.copy(), "agent_pos": self.obs["agent_pos"]}
        self._stale = False

    @torch.no_grad()
    def policy_action(self) -> np.ndarray:
        from lerobot.envs.utils import prepare_canonical_observation
        from lerobot.processor import policy_output_to_transition, transition_to_policy_action
        from lerobot.sim.integrations.utils import canonical_observation
        from lerobot.utils.constants import ACTION

        q = getattr(self.policy, "_queues", {}).get(ACTION) if self.fast else None
        if q is not None and len(q) > 0:   # exactly what select_action returns when its queue is not empty
            a = transition_to_policy_action(policy_output_to_transition(q.popleft()))
            a = self.post(a)
            a = self.env_post({ACTION: a})[ACTION]
            return a.to("cpu").numpy()[0]
        if self._stale:
            self._render()
        can = canonical_observation(self.obs)
        batch = {k: v[None] for k, v in can.items()}
        o = prepare_canonical_observation(batch)
        o["task"] = [self.desc]
        o = self.env_pre(o)
        o = self.pre(o)
        with torch.inference_mode():
            a = transition_to_policy_action(policy_output_to_transition(self.policy.select_action(o)))
        a = self.post(a)
        a = self.env_post({ACTION: a})[ACTION]
        return a.to("cpu").numpy()[0]

    # -- env ---------------------------------------------------------------------------------------
    def reset(self, seed: int):
        self.reset_policy()
        torch.manual_seed(seed)              # SmolVLA samples flow-matching noise: make episodes repeatable
        self.obs, _ = self.env.reset(seed=seed)
        self._stale = False                  # reset() rendered a fresh frame
        self.env._env.max_path_length = self.ext_limit   # raised horizon; standard-horizon success reported too
        self.t = 0
        self.last_action = np.zeros(4)
        self.flags = {}
        self.success_t = None

    def step(self, action: np.ndarray):
        action = np.asarray(action, dtype=np.float32)
        if self.fast:   # step the MetaWorld env directly; render later only if the policy needs the image
            raw, _, _, _, info = self.env._env.step(action)
            self.obs = {"pixels": self.obs["pixels"], "agent_pos": raw[:4]}
            self._stale = True
        else:
            self.obs, _, _, _, info = self.env.step(action)
        self.t += 1
        self.last_action = action.astype(np.float64)
        self.flags = {seg: bool(info.get(key, False)) for seg, key in SIGNAL.items()}
        if self.flags["finish"] and self.success_t is None:
            self.success_t = self.t
        return self.flags

    def policy_step(self):
        return self.step(self.policy_action())

    def goal(self, seg: str) -> bool:
        return self.flags.get(seg, False)

    def at_limit(self) -> bool:
        return self.t >= self.ext_limit

    # -- checkpoint / move-back ----------------------------------------------------------------------
    def hand(self) -> np.ndarray:
        return np.asarray(self.obs["agent_pos"][:3], dtype=np.float64)

    MOVE_GAIN = 0.2   # tuned on pick-place-v3 (a declared tuning task): hand returns to < 1 mm in 60 steps

    def checkpoint_pose(self) -> np.ndarray:
        """[hand xyz, last commanded gripper] (the commanded gripper, so a held object is not released)."""
        return np.concatenate([self.hand(), [self.last_action[3]]])

    def move_to(self, target: np.ndarray, move_steps: int, hold_steps: int):
        """Drive the hand back to the checkpoint with ordinary delta actions (MetaWorld moves its mocap target
        by action * 0.01 m per step), proportional gain MOVE_GAIN, gripper held at the checkpoint command."""
        for _ in range(move_steps + hold_steps):
            if self.at_limit():
                return
            d = (target[:3] - self.hand()) / 0.01 * self.MOVE_GAIN
            self.step(np.concatenate([np.clip(d, -1.0, 1.0), [target[3]]]))

    # -- full snapshot for the paired arms ---------------------------------------------------------
    def snapshot(self) -> dict:
        e = self.env._env
        d = e.data
        return {"qpos": d.qpos.copy(), "qvel": d.qvel.copy(), "act": d.act.copy(), "ctrl": d.ctrl.copy(),
                "mocap_pos": d.mocap_pos.copy(), "mocap_quat": d.mocap_quat.copy(), "time": float(d.time),
                "warm": d.qacc_warmstart.copy(), "path": e.curr_path_length,
                "prev_obs": None if e._prev_obs is None else np.copy(e._prev_obs),
                "stable": None if e._last_stable_obs is None else np.copy(e._last_stable_obs),
                "exc": e._did_see_sim_exception,
                "obs": {"pixels": self.obs["pixels"].copy(), "agent_pos": np.copy(self.obs["agent_pos"])},
                "stale": self._stale,
                "t": self.t, "last_action": self.last_action.copy(), "flags": dict(self.flags),
                "success_t": self.success_t}

    def restore(self, s: dict):
        import mujoco
        e = self.env._env
        d = e.data
        d.qpos[:] = s["qpos"]; d.qvel[:] = s["qvel"]; d.act[:] = s["act"]; d.ctrl[:] = s["ctrl"]  # noqa: E702
        d.mocap_pos[:] = s["mocap_pos"]; d.mocap_quat[:] = s["mocap_quat"]  # noqa: E702
        d.time = s["time"]; d.qacc_warmstart[:] = s["warm"]  # noqa: E702
        mujoco.mj_forward(e.model, d)
        e.curr_path_length = s["path"]
        e._prev_obs = None if s["prev_obs"] is None else np.copy(s["prev_obs"])
        e._last_stable_obs = None if s["stable"] is None else np.copy(s["stable"])
        e._did_see_sim_exception = s["exc"]
        self.obs = {"pixels": s["obs"]["pixels"].copy(), "agent_pos": np.copy(s["obs"]["agent_pos"])}
        self._stale = s.get("stale", False)
        self.t = s["t"]
        self.last_action = s["last_action"].copy()
        self.flags = dict(s["flags"])
        self.success_t = s["success_t"]
