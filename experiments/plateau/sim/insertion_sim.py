# insertion_sim.py — FROZEN parametric connector-insertion trace generator (Lane B, plateau). SIMULATION, not physics.
# Committed before any training. Do not edit after the freeze commit; any change must be a new file + new seal.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
#
# One cycle = approach -> contact/chamfer -> push -> seat (click) -> release -> retract, on a 128-step normalised timeline.
# Channels (12): Fx Fy Fz [N], Tx Ty Tz [Nm], gripper width [m], ee x y z [m], effort1 effort2 [Nm] (joint-effort proxies).
# Magnitudes calibrated on 554 real REASSEMBLE good inserts: baseline |F| ~14 N (tool + part load, Fz ~ -13.3 N), peaks 21-28 N,
# per-step noise ~0.32 / 0.25 / 0.91 N (x/y/z), torque peaks ~0.7 Nm, duration 12-21 s IQR, gripper ~0.012 m closed / ~0.08 m open.
import numpy as np

SETTINGS = dict(
    steps=128,
    noise_levels={"low": 0.6, "mid": 1.0, "high": 1.8},          # multiplier on the calibrated per-axis noise
    base_noise=[0.32, 0.25, 0.91],
    failure_modes=["half_seated", "misaligned", "dropped", "jammed", "slip"],
    dev=dict(n=40000, seed=1001, modes=["half_seated", "misaligned", "dropped"], noise=["low", "mid"], fail_frac=0.20),
    sealed_test=dict(n=10000, seed=9009, modes=["half_seated", "misaligned", "dropped", "jammed", "slip"], noise=["high"], fail_frac=0.20),
)
CH = ["Fx", "Fy", "Fz", "Tx", "Ty", "Tz", "grip", "x", "y", "z", "eff1", "eff2"]

def _smooth(a, k):
    if k < 2: return a
    w = np.ones(k) / k; return np.convolve(a, w, mode="same")

def cycle(rng, mode, noise):
    n = SETTINGS["steps"]; t = np.linspace(0, 1, n)
    dur = rng.uniform(8, 22)
    a = rng.uniform(.15, .30); b = a + rng.uniform(.08, .18); c = b + rng.uniform(.25, .40); rel = min(c + rng.uniform(.04, .10), .92)
    load = rng.uniform(12.0, 15.0); objw = rng.uniform(0.8, 3.0)           # tool+part load and part weight [N]
    depth = rng.uniform(0.005, 0.012); peak = rng.uniform(5, 14); click = rng.uniform(2.5, 7.0)
    if rng.random() < 0.15: click = rng.uniform(0.4, 1.5)                  # faint-click good seats (hard negatives)
    z0, zc = rng.uniform(0.04, 0.07), 0.0; lever = rng.uniform(0.04, 0.10); wc, wo = rng.uniform(.010, .014), rng.uniform(.075, .085)
    F = np.zeros((n, 3)); grip = np.full(n, wc); x = np.zeros(n); y = np.zeros(n); z = np.zeros(n)
    F[:, 2] = -load
    reach, seated, lat = 1.0, True, np.zeros(2)
    if mode == "half_seated": reach, seated = rng.uniform(0.5, 0.95), False
    if mode == "misaligned": reach, seated = rng.uniform(0.3, 0.7), False; lat = rng.uniform(4, 10, 2) * rng.choice([-1, 1], 2)
    if mode == "jammed": reach, seated = rng.uniform(0.1, 0.4), False; dur *= rng.uniform(1.3, 1.8)
    if mode == "slip": seated = False
    for i, ti in enumerate(t):
        if ti < a: z[i] = z0 * (1 - ti / a)                                   # approach
        elif ti < b:                                                          # contact / chamfer
            z[i] = zc; u = (ti - a) / (b - a); F[i, 0:2] += np.array([1.5, 1.0]) * np.sin(np.pi * u) * rng.uniform(.5, 1.5)
            F[i, 2] -= peak * 0.3 * u
        elif ti < c:                                                          # push
            u = (ti - b) / (c - b); uu = min(u, reach) if mode != "jammed" else min(u, reach)
            z[i] = zc - depth * uu
            fz = peak * (0.3 + 0.7 * uu)
            if mode == "jammed" and u > reach: fz = peak + rng.uniform(25, 40) * min(1, (u - reach) * 4)
            if mode == "half_seated" and u > reach: fz = peak * (0.3 + 0.7 * reach) * rng.uniform(1.0, 1.3)
            F[i, 2] -= fz + 0.6 * np.sin(40 * u) * rng.uniform(.2, 1.0)        # friction ripple
            F[i, 0:2] += lat * min(1, u * 3)
        elif ti < rel:                                                        # seat / hold
            z[i] = zc - depth * reach; F[i, 2] -= peak * 0.15 if seated else peak * (0.5 + 0.5 * reach)
            F[i, 0:2] += lat * 0.5
        else:                                                                 # release + retract
            u = (ti - rel) / (1 - rel); grip[i] = wo; z[i] = zc - depth * reach + 0.03 * u; F[i, 2] += objw   # part left in the board
    if seated:                                                                # seating click: short spike then drop
        k = int(c * n); F[k:k + 2, 2] -= click; F[k + 2:k + 4, 2] += click * 0.6
    if mode == "dropped":                                                     # part falls out of the fingers
        td = rng.uniform(0.05, 0.6); k = int(td * n)
        grip[k:] = np.minimum(grip[k:], rng.uniform(0.001, 0.003)); grip[int(rel * n):] = wo
        F[k:, 2] = -load + objw; F[k:, 0:2] = 0.0                              # load gone, no contact afterwards
    if mode == "slip":                                                        # contact force collapses while the arm keeps moving
        ts = rng.uniform(b + 0.05, c - 0.02); k = int(ts * n); drop = rng.uniform(0.5, 0.9)
        F[k:int(rel * n), 2] = -load - (-F[k:int(rel * n), 2] - load) * (1 - drop)
        grip[k:int(rel * n)] += rng.uniform(0.0005, 0.002)
    T = np.stack([-F[:, 1] * lever, F[:, 0] * lever, 0.02 * (F[:, 0] - F[:, 1])], 1)
    drift = np.outer(t, rng.normal(0, 0.6, 3))                                # sensor bias drift over the cycle
    s = SETTINGS["noise_levels"][noise] * np.array(SETTINGS["base_noise"])
    Fn = F + drift + rng.normal(0, 1, (n, 3)) * s
    Tn = T + rng.normal(0, 1, (n, 3)) * s.mean() * 0.03
    pos = np.stack([x + rng.normal(0, 2e-4, n), y + rng.normal(0, 2e-4, n), z + rng.normal(0, 2e-4, n)], 1)
    eff = np.stack([0.35 * Fn[:, 2] + 2.0 * z + rng.normal(0, .15, n), 0.25 * Fn[:, 0] - 0.2 * Fn[:, 2] + rng.normal(0, .15, n)], 1)
    g = grip + rng.normal(0, 1.5e-4, n)
    return np.column_stack([Fn, Tn, g, pos, eff]).astype(np.float32), float(dur)

def generate(split):
    cfg = SETTINGS[split]; rng = np.random.default_rng(cfg["seed"]); n = cfg["n"]
    nf = int(round(n * cfg["fail_frac"])); modes = ["success"] * (n - nf) + [cfg["modes"][i % len(cfg["modes"])] for i in range(nf)]
    rng.shuffle(modes); X, D, NZ = [], [], []
    for m in modes:
        nz = cfg["noise"][rng.integers(len(cfg["noise"]))]; xx, d = cycle(rng, m, nz); X.append(xx); D.append(d); NZ.append(nz)
    return dict(X=np.stack(X), dur=np.array(D, np.float32), mode=np.array(modes), noise=np.array(NZ), fail=np.array([m != "success" for m in modes]))
