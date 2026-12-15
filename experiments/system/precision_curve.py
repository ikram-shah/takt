# precision_curve.py — per-cell learning curve at 25/50/75/100% of each cell's training data (non-sealed, nested grouped 5-fold CV like R19).
# For each outer fold, a seeded subset of the training GROUPS (recordings / trials / scenes) is kept; inner out-of-fold scores on that subset
# set the thresholds (per-cell conformal commit alpha 0.8%, precision-95 reject); the model is fitted on the subset and scores the full outer
# test fold. Fast single-model recipes (labelled): HSR quarters GBM; REASSEMBLE stat+rich+post+chronos GBM; DROID proprio + camera PCA head with
# logistic regression. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data
from precision_push import DS, crc_pass, precision_fail, tally, cam_block
from sklearn.model_selection import GroupKFold
REC = {"hsr": (["quarters"], "gbm"), "reassemble": (["stat", "rich", "post", "chronos"], "gbm")}
out = {}
for ds in [d for d in DS if d != "droid:IRIS"]:
    d = data.load(ds); y = d["y"].astype(int); g = d["group"]
    feats, model = REC.get(ds, (["x", "CAM"], "cam_logreg"))
    X = np.nan_to_num(np.hstack([cam_block(ds, d) if f == "CAM" else d["blocks"][f] for f in feats]).astype(np.float32)); res = {}
    for frac in (0.25, 0.5, 0.75, 1.0):
        dec = np.zeros(len(y), int); ntr = []
        for i, (a, b) in enumerate(GroupKFold(5).split(X, y, g)):
            ug = np.unique(g[a]); keep = np.random.default_rng(100 + i).choice(ug, max(3, int(round(frac * len(ug)))), replace=False); aa = a[np.isin(g[a], keep)]
            if len(np.unique(g[aa])) < 3 or y[aa].sum() < 5 or (y[aa] == 0).sum() < 5: dec[b] = 0; continue
            si, _ = core.oof(X[aa], y[aa], g[aa], model); yi = y[aa].astype(bool); tf = precision_fail(si, yi, 0.95); tp = min(crc_pass(si[yi], 0.008), tf)
            st = core.model(model).fit(X[aa], y[aa]).score(X[b]); dec[b] = np.where(st <= tp, 1, np.where(st > tf, -1, 0)); ntr.append(len(aa))
        t = tally(dec, y); res[f"{int(frac * 100)}%"] = dict(train_rows_per_fold=int(np.mean(ntr)) if ntr else 0, **{k: t[k] for k in ("let_through", "to_person", "good_committed", "reject_precision")})
        print("curve", ds, frac, "person", t["to_person"][:2], "LT", t["let_through"][:2], flush=True)
    out[ds] = dict(recipe=f"{'+'.join(feats)} / {model}", points=res)
json.dump(out, open("experiments/system/reports/precision_push/learning_curve_round3.json", "w"), indent=1, default=float); print("CURVE DONE", flush=True)
