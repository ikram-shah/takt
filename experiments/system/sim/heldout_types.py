# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# heldout_types.py — held-out insertion failure types for unseen-type tests. SIMULATION, not physics.
#
# Implements experiments/system/sim/CONTRACT.md. The timeline, channel units, load / noise / drift model and the
# nominal parameter ranges are taken from the frozen generator experiments/plateau/sim/insertion_sim.py (imported,
# never edited). The nominal trace is rebuilt here (the frozen cycle() exposes no hooks) and each held-out mode
# changes the mechanism inside it. Each mode is a distinct mechanism taken from a published failure taxonomy (SOURCES);
# none is a renamed half_seated / misaligned / dropped / popped / jammed / slip.
#
# Channels: insertion_sim.CH = Fx Fy Fz [N], Tx Ty Tz [Nm], grip [m], x y z [m], eff1 eff2 [Nm].
# Some modes are subtle in the robot channels on purpose; `state` carries the ground truth for the other sensors.
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "plateau", "sim"))
import insertion_sim as _sim  # noqa: E402

CH = _sim.CH
SETTINGS = _sim.SETTINGS

MODES = ["wedged", "key_rotated", "wrong_hole", "foreign_object", "premature_release", "retract_snag"]

# REBOOT (arXiv 2609.22591, Ofori-Ampofo, Kahou, Thekinen, 18 Sep 2026) verified 2026-12-07 against the paper's own text,
# 'Failure mode annotation': it defines 'Premature release' and 'Off-axis collision ... during transport or retraction, displacing
# the workpiece'. Mechanisms unchanged.
SOURCES = {
    "wedged": "Whitney (1982), 'Quasi-static assembly of compliantly supported rigid parts', J. Dyn. Sys. Meas. Control "
              "104(1); peg-in-hole failure taxonomy: WEDGING (two-point contact, geometric, compressive trapping partway "
              "in the hole), the category Whitney separates from jamming (force-direction failure). Restated in "
              "'Advances in Robotic Peg-in-Hole Assembly: A Comprehensive Review', Chin. J. Mech. Eng. (2025).",
    "key_rotated": "Duan et al. (2024), AHA / FailGen (ICLR 2025), failure mode 'Incorrect rotation'; also Lu/Ye et al. "
                   "(2025) RoboFAC taxonomy, Motion Planning Error: 'Orientation Deviation'. Here: connector yawed so "
                   "the polarisation key lands on the housing.",
    "wrong_hole": "Pacaud et al. (2025), Guardian (arXiv 2512.01946), execution failure 'Wrong object state or placement' "
                  "(correct object, action completes, wrong final placement); also RoboFAC Motion Planning Error "
                  "'Position Deviation'. Here: fully seated in the adjacent hole one pitch away.",
    "foreign_object": "Liu, Bahety, Song (2023), REFLECT / RoboFail taxonomy (CoRL 2023), Execution Failures: "
                      "'Failed execution: environment' (action blocked by another object). Here: debris / burr in the "
                      "hole bottoms the part out early.",
    "premature_release": "REBOOT precision-assembly failure dataset (arXiv 2609.22591, 2026), failure mode 'Premature "
                         "release' (gripper opens before the object is fully seated); also RoboFAC Execution Control "
                         "Error 'Timing Error'.",
    "retract_snag": "REBOOT precision-assembly failure dataset (arXiv 2609.22591, 2026), failure mode 'Off-axis "
                    "collision' (arm or held object collides with fixtures during transport or retraction, displacing "
                    "the workpiece). Here: a finger snags the seated part on retract and drags it partly out.",
}


def _finish(rng, noise, F, Text, grip, x, y, z, lever, t):
    """Same sensor model as insertion_sim.cycle (torque from lever arm, drift, per-axis noise, effort proxies)."""
    n = len(t)
    T = np.stack([-F[:, 1] * lever, F[:, 0] * lever, 0.02 * (F[:, 0] - F[:, 1])], 1) + Text
    drift = np.outer(t, rng.normal(0, 0.6, 3))
    s = SETTINGS["noise_levels"][noise] * np.array(SETTINGS["base_noise"])
    Fn = F + drift + rng.normal(0, 1, (n, 3)) * s
    Tn = T + rng.normal(0, 1, (n, 3)) * s.mean() * 0.03
    pos = np.stack([x + rng.normal(0, 2e-4, n), y + rng.normal(0, 2e-4, n), z + rng.normal(0, 2e-4, n)], 1)
    eff = np.stack([0.35 * Fn[:, 2] + 2.0 * z + rng.normal(0, .15, n),
                    0.25 * Fn[:, 0] - 0.2 * Fn[:, 2] + rng.normal(0, .15, n)], 1)
    g = grip + rng.normal(0, 1.5e-4, n)
    return np.column_stack([Fn, Tn, g, pos, eff]).astype(np.float32)


def cycle(rng, mode, noise):
    if mode not in MODES:
        raise ValueError(f"unknown held-out mode {mode!r}")
    if noise not in SETTINGS["noise_levels"]:
        raise ValueError(f"unknown noise level {noise!r}")
    n = SETTINGS["steps"]; t = np.linspace(0, 1, n)
    # nominal parameters: same ranges as insertion_sim.cycle
    dur = rng.uniform(8, 22)
    a = rng.uniform(.15, .30); b = a + rng.uniform(.08, .18); c = b + rng.uniform(.25, .40)
    rel = min(c + rng.uniform(.04, .10), .92)
    load = rng.uniform(12.0, 15.0); objw = rng.uniform(0.8, 3.0)
    depth = rng.uniform(0.005, 0.012); peak = rng.uniform(5, 14); click = rng.uniform(2.5, 7.0)
    if rng.random() < 0.15: click = rng.uniform(0.4, 1.5)
    z0, zc = rng.uniform(0.04, 0.07), 0.0; lever = rng.uniform(0.04, 0.10)
    wc, wo = rng.uniform(.010, .014), rng.uniform(.075, .085)
    F = np.zeros((n, 3)); Text = np.zeros((n, 3)); grip = np.full(n, wc)
    x = np.zeros(n); y = np.zeros(n); z = np.zeros(n)
    F[:, 2] = -load
    chamfer_amp = rng.uniform(.5, 1.5)
    ripple_amp = rng.uniform(.2, 1.0)

    reach, seated = 1.0, True
    st = dict(seat=1.0, present=True, tilt_deg=0.0, lateral_mm=0.0)

    # ---- mode parameters ------------------------------------------------------------------------------------------
    if mode == "wedged":
        # angular error at first two-point contact -> internal compressive couple traps the part partway.
        reach, seated = rng.uniform(0.35, 0.80), False
        tilt = rng.uniform(0.8, 3.0); M = rng.uniform(0.10, 0.35) * rng.choice([-1, 1], 2)   # contact couple [Nm]
        extra = rng.uniform(1.05, 1.5)                                                    # modest extra push, no spike
        dur *= rng.uniform(1.0, 1.3)
        st.update(seat=reach, tilt_deg=tilt, lateral_mm=rng.uniform(0.05, 0.5))
    elif mode == "key_rotated":
        # yaw error: key face rides on the housing; the cam surface turns some push into twist (Tz).
        reach, seated = rng.uniform(0.12, 0.35), False
        yaw_tq = rng.uniform(0.04, 0.18) * rng.choice([-1, 1])                             # [Nm] about the axis
        stall = rng.uniform(2.0, 7.0)
        st.update(seat=reach, tilt_deg=rng.uniform(0.0, 1.0), lateral_mm=rng.uniform(0.0, 0.4))
    elif mode == "wrong_hole":
        # placement error by one connector pitch; the part seats normally in the neighbouring hole.
        pitch = rng.choice([2.0, 2.54, 3.0, 3.96, 5.08]) * 1e-3 * rng.uniform(0.95, 1.05)
        axis = rng.integers(2); sgn = rng.choice([-1, 1])
        st.update(seat=1.0, tilt_deg=rng.uniform(0.0, 0.5), lateral_mm=pitch * 1e3)
    elif mode == "foreign_object":
        # debris in the cavity: normal insertion until the part bottoms on it, then a stiff hard stop.
        chip = rng.uniform(0.0005, 0.0025)
        reach, seated = float(np.clip(1 - chip / depth, 0.55, 0.93)), False
        stiff = rng.uniform(3.0, 10.0); off = rng.uniform(0.3, 2.0) * rng.choice([-1, 1], 2)
        st.update(seat=reach, tilt_deg=rng.uniform(0.3, 4.0), lateral_mm=rng.uniform(0.0, 0.6))
    elif mode == "premature_release":
        # timing error: gripper opens before the click; subtle half of the time (opens only a few steps early).
        if rng.random() < 0.5: t_open = rng.uniform(b + 0.35 * (c - b), c - 0.08)
        else: t_open = rng.uniform(c - 0.07, c - 0.01)
        prog = (t_open - b) / (c - b)
        reach, seated = prog, False
        rel = t_open
        dur *= rng.uniform(0.85, 1.0)
        settle = rng.uniform(0.75, 1.0)
        st.update(seat=float(np.clip(prog * settle, 0, 1)), tilt_deg=rng.uniform(2.0, 15.0) * (1.1 - prog),
                  lateral_mm=rng.uniform(0.1, 1.5))
    elif mode == "retract_snag":
        # seats and clicks normally; a finger catches the part on the way up and drags it partly out.
        t_snag = rng.uniform(0.05, 0.40); snag_len = rng.uniform(0.02, 0.06)
        pull = rng.uniform(1.0, 3.0) if rng.random() < 0.4 else rng.uniform(3.0, 10.0)   # [N]; weak snags are subtle
        side = rng.uniform(0.3, 2.0) * rng.choice([-1, 1], 2)
        if rng.random() < 0.15 and pull > 5.0:
            st.update(seat=0.0, present=False, tilt_deg=rng.uniform(20.0, 80.0), lateral_mm=rng.uniform(5.0, 20.0))
        else:
            st.update(seat=rng.uniform(0.3, 0.85), tilt_deg=rng.uniform(2.0, 12.0), lateral_mm=rng.uniform(0.2, 2.0))

    # ---- timeline --------------------------------------------------------------------------------------------------
    for i, ti in enumerate(t):
        if ti < a:
            z[i] = z0 * (1 - ti / a)
        elif ti < b:
            z[i] = zc; u = (ti - a) / (b - a)
            F[i, 0:2] += np.array([1.5, 1.0]) * np.sin(np.pi * u) * chamfer_amp
            F[i, 2] -= peak * 0.3 * u
        elif ti < c and (mode != "premature_release" or ti < rel):
            u = (ti - b) / (c - b); uu = min(u, reach)
            z[i] = zc - depth * uu
            fz = peak * (0.3 + 0.7 * uu)
            if mode == "wedged" and u > reach:
                g = min(1, (u - reach) * 6)
                fz = peak * (0.3 + 0.7 * reach) * (1 + (extra - 1) * g)
                Text[i, 0:2] += M * g
            if mode == "key_rotated" and u > reach:
                g = min(1, (u - reach) * 5)
                fz = peak * (0.3 + 0.7 * reach) + stall * g
                Text[i, 2] += yaw_tq * g
            if mode == "key_rotated" and u > reach * 0.6:
                Text[i, 2] += yaw_tq * 0.3                                      # cam engagement before stall
            if mode == "foreign_object" and u > reach:
                g = min(1, (u - reach) * 25)                                    # hard stop: 1-2 steps
                fz = peak * (0.3 + 0.7 * reach) + stiff * g
                F[i, 0:2] += off * g
            F[i, 2] -= fz + 0.6 * np.sin(40 * u) * ripple_amp
        elif ti < rel:
            z[i] = zc - depth * reach
            if seated: F[i, 2] -= peak * 0.15
            elif mode == "wedged":
                F[i, 2] -= peak * (0.3 + 0.7 * reach) * extra * 0.8
                Text[i, 0:2] += M * 0.8                                         # couple persists while held
            elif mode == "key_rotated":
                F[i, 2] -= (peak * (0.3 + 0.7 * reach) + stall) * 0.7; Text[i, 2] += yaw_tq * 0.6
            elif mode == "foreign_object":
                F[i, 2] -= (peak * (0.3 + 0.7 * reach) + stiff) * 0.8; F[i, 0:2] += off * 0.6
            else:
                F[i, 2] -= peak * (0.5 + 0.5 * reach)
        else:
            u = (ti - rel) / (1 - rel); grip[i] = wo
            z[i] = zc - depth * reach + 0.03 * u
            F[i, 2] += objw                                                     # part left in the board
            if mode == "retract_snag" and t_snag <= u < t_snag + snag_len:
                v = (u - t_snag) / snag_len
                F[i, 2] += pull * v                                             # upward drag builds, then lets go
                F[i, 0:2] += side * v
                z[i] -= 0.002 * v * min(1.0, pull / 6.0)                        # arm lags a little against the snag

    if seated:                                                                  # seating click
        k = int(c * n); F[k:k + 2, 2] -= click; F[k + 2:k + 4, 2] += click * 0.6
    if mode == "wrong_hole":
        (x if axis == 0 else y)[:] += sgn * pitch * np.clip(t / max(a, 1e-6), 0, 1)  # ends up one pitch off

    X = _finish(rng, noise, F, Text, grip, x, y, z, lever, t)
    state = dict(seat=float(np.clip(st["seat"], 0.0, 1.0)), present=bool(st["present"]),
                 tilt_deg=float(st["tilt_deg"]), lateral_mm=float(st["lateral_mm"]))
    return X, float(dur), state
