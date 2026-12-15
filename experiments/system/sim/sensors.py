# sensors.py — SIMULATION sensors from the part's end state (seat, present, tilt_deg, lateral_mm). SIMULATION, not physics.
# none: robot channels only. tap: a verify tap after release (as plateau v2, generalised to the state). cam: a part camera that
# estimates seat depth / tilt / lateral offset / presence with noise, a pixel floor and occlusions.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import numpy as np
NOISE = {"low": 0.6, "mid": 1.0, "high": 1.8}

def base_state(rng, mode):
    """end state for the frozen generator's modes (seen types); held-out types bring their own state"""
    if mode == "success": return dict(seat=1.0, present=True, tilt_deg=float(rng.uniform(0, 0.5)), lateral_mm=float(rng.uniform(0, 0.2)))
    if mode == "dropped": return dict(seat=0.0, present=False, tilt_deg=0.0, lateral_mm=0.0)
    if mode == "half_seated": return dict(seat=float(rng.uniform(0.5, 0.95)), present=True, tilt_deg=float(rng.uniform(0, 1.5)), lateral_mm=float(rng.uniform(0, 0.3)))
    if mode == "misaligned": return dict(seat=float(rng.uniform(0.3, 0.7)), present=True, tilt_deg=float(rng.uniform(1, 5)), lateral_mm=float(rng.uniform(0.4, 2.0)))
    if mode == "jammed": return dict(seat=float(rng.uniform(0.1, 0.4)), present=True, tilt_deg=float(rng.uniform(0.5, 3)), lateral_mm=float(rng.uniform(0, 0.5)))
    if mode == "slip": return dict(seat=float(rng.uniform(0.4, 0.9)), present=True, tilt_deg=float(rng.uniform(0, 3)), lateral_mm=float(rng.uniform(0, 0.8)))
    raise ValueError(mode)

def tap(rng, st, noise, n=32):
    """verify tap: tool moves 1.5 mm below the nominal seated top and back. Channels Fz [N], z [mm], Fx [N]."""
    t = np.linspace(0, 1, n); stroke = 1.5 * np.sin(np.pi * t); depth = rng.uniform(5, 12); kp, kb = rng.uniform(6, 10), rng.uniform(2, 4)
    if st["present"]:
        protrude = (1 - st["seat"]) * depth; fz = kp * np.maximum(0, stroke + protrude)
        fx = (0.8 * st["lateral_mm"] + 0.15 * st["tilt_deg"]) * rng.uniform(0.7, 1.3) * np.sin(np.pi * t)
    else: fz = kb * np.maximum(0, stroke - rng.uniform(0.8, 1.4)); fx = np.zeros(n)
    s = NOISE[noise] * np.array([0.32, 0.91])
    return np.column_stack([fz + rng.normal(0, s[1], n), stroke + rng.normal(0, 0.05, n), fx + rng.normal(0, s[0], n)]).astype(np.float32)

def cam(rng, st, noise):
    """part camera: [seat depth error mm, tilt deg, lateral mm, present score, occluded]. Occluded views read NaN."""
    k = NOISE[noise]; depth = rng.uniform(5, 12)
    if rng.random() < 0.08 * k: return np.array([np.nan, np.nan, np.nan, np.nan, 1.0], np.float32)
    q = lambda v, step: np.round(v / step) * step                                      # pixel floor
    if not st["present"]: return np.array([np.nan, np.nan, np.nan, float(rng.normal(0.1, 0.1 * k)), 0.0], np.float32)
    return np.array([q((1 - st["seat"]) * depth + rng.normal(0, 0.35 * k), 0.25), q(st["tilt_deg"] + rng.normal(0, 0.8 * k), 0.5),
                     q(st["lateral_mm"] + rng.normal(0, 0.3 * k), 0.25), float(rng.normal(0.9, 0.1 * k)), 0.0], np.float32)

def trace_stats(x):
    """per-channel stats on (n, T, C) traces: mean std max min first last max|diff| + quarter means"""
    cols = []
    for c in range(x.shape[2]):
        v = x[:, :, c]; Q = v.shape[1] // 4; d = np.abs(np.diff(v, axis=1))
        cols += [v.mean(1), v.std(1), v.max(1), v.min(1), v[:, 0], v[:, -1], d.max(1)] + [v[:, k * Q:(k + 1) * Q].mean(1) for k in range(4)]
    return np.column_stack(cols).astype(np.float32)
