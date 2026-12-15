# p_layer.py — the probe winner as a drop-in loop layer "P": gripper position change in the 1 s after a step.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
#
# Uses the goal05 v2 post-step window that layers.py already loads (PO: 16 samples x 15 channels, grip = cols 6+7;
# PV: post window valid). No new data. Score = |robust z| vs good runs of the same verb in the fit rows (median/MAD,
# >= 20 goods per verb else all goods); invalid post window -> 0 (never fires). Not learned, so no model to drift.
#
# In goal06/loop.py (after layers.py is exec'd, so M, Y, VERB, PO, PV exist), add to layer_scores(A, B, fr):
#     from p_layer import p_score                                     # experiments/probes on sys.path
#     out[("P", 1.0)] = (inner(lambda a, b: p_score(a, b, PO, PV, Y, VERB)), p_score(A, B, PO, PV, Y, VERB))
# and list ["P", 1.0] in the round's "layers" (see r6_proposal.json).
import numpy as np

def post_grip_change(PO, PV):
    g = PO[:, :, 6] + PO[:, :, 7]
    return np.where(PV, g[:, -1] - g[:, 0], np.nan)

def p_score(fit_rows, rows, PO, PV, Y, VERB, min_good=20):
    x = post_grip_change(PO, PV); good = fit_rows[Y[fit_rows] == 0]; out = np.zeros(len(rows))
    for v in set(VERB[rows]):
        g = x[good][VERB[good] == v]
        if np.sum(~np.isnan(g)) < min_good: g = x[good]
        med = np.nanmedian(g); sc = 1.4826 * np.nanmedian(np.abs(g - med)) + 1e-6
        m = VERB[rows] == v; out[m] = np.nan_to_num(np.abs((x[rows][m] - med) / sc), nan=0.0)
    return out
