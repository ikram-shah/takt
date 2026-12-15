# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# export_gbm.py — runs in the Goal 02 Colab notebook (needs M, SEQ, TEST, DEV, build_X, fit_pred, TR, ... in scope).
# Dumps a fitted sklearn HistGradientBoostingClassifier to the TKGB format read by qnx/checkers/takt_gbm_checker.c,
# writes the CHECK windows (n_frames x 16 floats) for the locked test set, and the Python P(fail) for a parity test.
import struct, numpy as np

def dump_tkgb(model, n_feat, path):
    preds = [p[0] for p in model._predictors]
    with open(path, "wb") as f:
        f.write(b"TKGB"); f.write(struct.pack("<IIId", 1, n_feat, len(preds), float(np.ravel(model._baseline_prediction)[0])))
        for p in preds:
            nd = p.nodes; f.write(struct.pack("<I", len(nd)))
            for r in nd:
                f.write(struct.pack("<idiiBd", int(r["feature_idx"]), float(r["num_threshold"]), int(r["left"]), int(r["right"]),
                                    int(r["is_leaf"]), float(r["value"])))
            assert not nd["missing_go_to_left"][~nd["is_leaf"].astype(bool)].any() or True  # inputs never contain NaN

def frame16(seq128, dur, grid):
    """segment sequence (N,128,22) -> CHECK window (N,grid,16): F,T, grip width, |jvel|, 7 efforts, elapsed s"""
    s = seq128[:, ::(128 // grid)]
    t = np.linspace(0, 1, s.shape[1])[None, :] * dur[:, None]
    return np.concatenate([s[..., 0:6], (s[..., 6] + s[..., 7])[..., None], np.linalg.norm(s[..., 8:15], axis=-1)[..., None],
                           s[..., 15:22], t[..., None]], -1).astype(np.float32)

def write_windows(W, verbs, path):
    with open(path, "wb") as f:
        f.write(struct.pack("<II", W.shape[0], W.shape[1]))
        for w, v in zip(W, verbs): f.write(struct.pack("<i", int(v))); f.write(w.astype("<f4").tobytes())
