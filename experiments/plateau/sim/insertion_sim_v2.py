# insertion_sim_v2.py — plateau v2 settings on top of the FROZEN generator (insertion_sim.py is imported, never edited).
# SIMULATION, not physics. Adds (1) a short VERIFY TAP after each insertion (a light push on the part: the next-step check) and
# (2) a new failure type "popped": the insertion is a normal good insertion (click and all), then the part pops out after
# release, so it is visible ONLY in the verify tap. Frozen before any v2 training. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import numpy as np
from insertion_sim import cycle, SETTINGS as S1

SETTINGS = dict(
    tap_steps=32,
    dev=dict(n=40000, seed=2001, modes=["half_seated", "misaligned", "dropped", "popped"], noise=["low", "mid"], fail_frac=0.20),
    sealed_test=dict(n=10000, seed=9010, modes=["half_seated", "misaligned", "dropped", "popped", "jammed", "slip"], noise=["high"], fail_frac=0.20),
)

def seat_state(rng, mode):
    """how far the part ends up seated (1 = fully), and whether a part is there at all"""
    if mode in ("success",): return 1.0, True
    if mode == "popped": return 0.0, rng.random() < 0.5            # popped out: lying loose on the board or gone
    if mode == "dropped": return 0.0, False
    if mode == "half_seated": return rng.uniform(0.5, 0.95), True
    if mode == "misaligned": return rng.uniform(0.3, 0.7), True
    if mode == "jammed": return rng.uniform(0.1, 0.4), True
    if mode == "slip": return rng.uniform(0.4, 0.9), True
    raise ValueError(mode)

def tap(rng, mode, noise):
    """verify tap: the tool moves 1.5 mm below the nominal seated top and back. Channels: Fz [N], z [mm], Fx [N]."""
    n = SETTINGS["tap_steps"]; t = np.linspace(0, 1, n); stroke = 1.5 * np.sin(np.pi * t)       # mm below nominal top
    depth_mm = rng.uniform(5, 12); s, present = seat_state(rng, mode); k_part = rng.uniform(6, 10); k_board = rng.uniform(2, 4)
    protrude = (1 - s) * depth_mm if present and s > 0 else 0.0                                   # part sticks out by this much
    if mode == "popped" and present: protrude = rng.uniform(0.3, 1.2)                             # loose part lying on top
    if present: fz = k_part * np.maximum(0, stroke + protrude)                                     # part takes the load
    else: fz = k_board * np.maximum(0, stroke - rng.uniform(0.8, 1.4))                             # no part: tool reaches the board late
    fx = (rng.uniform(1, 3) * np.sin(np.pi * t)) if mode == "misaligned" else np.zeros(n)
    s_ = S1["noise_levels"][noise] * np.array(S1["base_noise"])
    return np.column_stack([fz + rng.normal(0, s_[2], n), stroke + rng.normal(0, 0.05, n), fx + rng.normal(0, s_[0], n)]).astype(np.float32)

def generate(split):
    cfg = SETTINGS[split]; rng = np.random.default_rng(cfg["seed"]); n = cfg["n"]
    nf = int(round(n * cfg["fail_frac"])); modes = ["success"] * (n - nf) + [cfg["modes"][i % len(cfg["modes"])] for i in range(nf)]
    rng.shuffle(modes); X, TP, D, NZ = [], [], [], []
    for m in modes:
        nz = cfg["noise"][rng.integers(len(cfg["noise"]))]
        xx, d = cycle(rng, "success" if m == "popped" else m, nz)                                   # popped: the step itself looks good
        X.append(xx); TP.append(tap(rng, m, nz)); D.append(d); NZ.append(nz)
    return dict(X=np.stack(X), tap=np.stack(TP), dur=np.array(D, np.float32), mode=np.array(modes), noise=np.array(NZ), fail=np.array([m != "success" for m in modes]))
