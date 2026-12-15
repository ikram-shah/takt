# place_layer.py — goal06 r8 (post-exam): non-learned place check. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# For place steps only: (1) how early in the step the gripper opens (fraction of the step; one-sided: early is bad),
# (2) pose z change in the 1 s after the step (one-sided: no retreat is bad). Robust z vs GOOD place runs of the fit rows.
# Non-place steps score 0. Feature choice was made after looking at the 11 dev place failures (selection bias, stated).
import numpy as np
def place_feats(rows, SEQ, PO, PV):
    g = SEQ[rows][:, :, 6] + SEQ[rows][:, :, 7]; open_frac = (np.argmax(np.diff(g, axis=1), 1) + 1) / g.shape[1]
    post_dz = np.where(PV[rows], PO[rows][:, -1, 10] - PO[rows][:, 0, 10], np.nan)
    return open_frac, post_dz
def pl_score(fit_rows, rows, SEQ, PO, PV, Y, VERB):
    good = fit_rows[(Y[fit_rows] == 0) & (VERB[fit_rows] == "place")]; out = np.zeros(len(rows)); m = VERB[rows] == "place"
    if m.sum() == 0 or len(good) < 20: return out
    fg, fr = place_feats(good, SEQ, PO, PV), place_feats(rows[m], SEQ, PO, PV); zs = []
    for a, b in zip(fg, fr):
        med = np.nanmedian(a); sc = 1.4826 * np.nanmedian(np.abs(a - med)) + 1e-6; zs.append(np.nan_to_num((med - b) / sc, nan=0.0))
    out[m] = np.max(zs, 0); return out
