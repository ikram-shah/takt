# precision_cascade.py — "look again" / specialist second look on the unsure band (precision push round 3, 2026-12-11 night).
# Non-sealed data only; nested grouped 5-fold CV; every threshold, model and band is fitted on training-fold data only.
# Stage 1 decides at the end of the step. Steps it is unsure about get a second look by a stage-2 model trained ONLY on the training folds'
# unsure band, with more evidence:
#   REASSEMBLE  stage 1 = step-end features only (no post-window); stage 2 adds the 1 s post-window (robot sensors after the step),
#               the wrist-camera embeddings and Chronos  -> "look again": the step waits ~1 s more (counted as beat usage).
#   DROID       stage 1 = proprio (+ the R19 camera choice); stage 2 = proprio + full camera evidence (3 cams x first/last frame), 64-PC head.
#   HSR         stage 1 = R19 choice; stage 2 = F/T quarters + head-camera crop.
# Let-through budget split: stage 1 commits at alpha1 = 0.4% of training failures; stage 2 commits in the band at a rate chosen so its
# expected let-through is <= 0.4% of ALL training failures (alpha2 = 0.004 * F_all / F_band, capped). Reject sides: rejection precision >= 95%.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data
from precision_push import DS, load, crc_pass, precision_fail, tally, prev_block, cam_block, CamHead
from precision_rounds2 import best_by_inner_auc, pool_names
from sklearn.model_selection import GroupKFold
CK = "runs/system/precision_cascade"; os.makedirs(CK, exist_ok=True); OUT = "experiments/system/reports/precision_push"
R19POOL = ["cam_lr", "cam_bag", "cam64_bag", "cam64_deep", "cam128_deep", "cam128_bag"]
def feats(ds, d, which):
    if which == "s1_reassemble": return np.hstack([d["blocks"]["stat"], d["blocks"]["rich"]])                       # step end only
    if which == "s2_reassemble": return np.hstack([d["blocks"][b] for b in ("stat", "rich", "post", "chronos", "hand")])  # + 1 s after
    if which == "s2_hsr": return np.hstack([d["blocks"]["quarters"], d["blocks"]["crop"]])
    if which == "s2_droid": return np.hstack([d["blocks"]["x"], cam_block(ds, d)])
def mk(which):
    return "cam64_bag5" if which == "s2_droid" else "gbm"
def stage1(ds, d):
    """stage-1 scores (outer test + inner OOF per fold). REASSEMBLE: a step-end-only model scored here; others: the stored R19 choice."""
    y = d["y"].astype(int); g = d["group"]
    if ds == "reassemble":
        p = f"{CK}/s1_reassemble.npz"
        if not os.path.exists(p):
            X = np.nan_to_num(feats(ds, d, "s1_reassemble").astype(np.float32)); s = np.zeros(len(y)); fold = np.zeros(len(y), int); inner = {}
            for i, (a, b) in enumerate(GroupKFold(5).split(X, y, g)):
                si, _ = core.oof(X[a], y[a], g[a], "gbm"); inner[i] = (a, si); s[b] = core.model("gbm").fit(X[a], y[a]).score(X[b]); fold[b] = i
            np.savez_compressed(p, score=s, fold=fold, **{f"in{i}_rows": inner[i][0] for i in inner}, **{f"in{i}_score": inner[i][1] for i in inner})
        z = np.load(p); return dict(score=z["score"], fold=z["fold"], y=y, inner={i: (z[f"in{i}_rows"], z[f"in{i}_score"]) for i in range(5)})
    D, _ = best_by_inner_auc(ds, pool_names(ds, R19POOL)); return D
def run(ds):
    p = f"{CK}/{ds.replace(':', '_')}.npz"
    if os.path.exists(p): z = np.load(p); return z["dec"], z["y"], z["looked"]
    d = data.load(ds); y = d["y"].astype(bool); g = d["group"]; D = stage1(ds, d)
    which = "s2_" + ds.split(":")[0]; X2 = np.nan_to_num(feats(ds, d, which).astype(np.float32)); m2 = mk(which)
    dec = np.zeros(len(y), int); looked = np.zeros(len(y), bool)
    for i in range(5):
        a, si = D["inner"][i]; yi = y[a]; b = np.where(D["fold"] == i)[0]; so = D["score"][b]
        tf1 = precision_fail(si, yi, 0.95); tp1 = min(crc_pass(si[yi], 0.004), tf1)
        dec[b[so <= tp1]] = 1; dec[b[so > tf1]] = -1
        band_tr = a[(si > tp1) & (si <= tf1)]; band_te = b[(so > tp1) & (so <= tf1)]; looked[band_te] = True
        if len(band_tr) < 30 or y[band_tr].sum() < 5 or (~y[band_tr]).sum() < 5 or len(np.unique(g[band_tr])) < 3: continue
        s2_in, _ = core.oof(X2[band_tr], y[band_tr].astype(int), g[band_tr], m2)
        f_all, f_band = int(yi.sum()), int(y[band_tr].sum()); a2 = min(1.0, 0.004 * f_all / max(f_band, 1))
        tf2 = precision_fail(s2_in, y[band_tr], 0.95); tp2 = min(crc_pass(s2_in[y[band_tr]], a2), tf2)
        s2_te = core.model(m2).fit(X2[band_tr], y[band_tr].astype(int)).score(X2[band_te])
        dec[band_te[s2_te <= tp2]] = 1; dec[band_te[s2_te > tf2]] = -1
    np.savez_compressed(p, dec=dec, y=y, looked=looked); print("cascade", ds, tally(dec, y)["to_person"][:2], "looked again", int(looked.sum()), flush=True)
    return dec, y, looked
if __name__ == "__main__":
    os.nice(10); res = {}; parts = []
    for ds in DS:
        dec, y, looked = run(ds); t = tally(dec, y); t["looked_again"] = [int(looked.sum()), int(len(y))]; res[ds] = t; parts.append((dec, y))
    P = tally(np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts]))
    json.dump(dict(round="R22", per_dataset=res, pooled=P), open(f"{OUT}/cascade_R22.json", "w"), indent=1, default=float)
    print("R22 POOLED", P["let_through"][:2], P["to_person"][:2], P["good_committed"][:2], P["rejected"][0], P["reject_precision"][:2], flush=True)
