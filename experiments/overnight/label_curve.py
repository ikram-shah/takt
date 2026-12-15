# label_curve.py — how many labelled failures a cell needs (protocol locked in DECISIONS.md 2026-12-07). Post-exam.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, glob
_a = sys.argv; sys.argv = ["percell.py"]
src = open("experiments/overnight/percell.py").read().split("out = {}")[0]; exec(src); sys.argv = _a
def curve(name, X, y, groups):
    tr, te = next(GroupShuffleSplit(1, test_size=0.3, random_state=SEED).split(X, y, groups)); yt = y[te]
    ftr, gtr = tr[y[tr]], tr[~y[tr]]; rng = np.random.default_rng(SEED); res = {}
    for K in (25, 50, 100, "all"):
        k = len(ftr) if K == "all" else K
        if k > len(ftr): res[str(K)] = f"skipped: {len(ftr)} train failures"; continue
        cs, fs = [], []
        for d in range(1 if K == "all" else 10):
            sub = np.concatenate([rng.choice(ftr, k, replace=False), gtr]); ys = y[sub]
            oof = np.zeros(len(sub))
            for a, b in KFold(3, shuffle=True, random_state=0).split(sub): oof[b] = gbm().fit(X[sub][a], ys[a]).predict_proba(X[sub][b])[:, 1]
            ste = gbm().fit(X[sub], ys).predict_proba(X[te])[:, 1]
            goods = np.where(~ys)[0]; c = rng.choice(goods, 50, replace=False); cut = np.sort(oof[c])[k_conf(50, 0.05) - 1]
            f = ste > cut; cs.append(int(f[yt].sum())); fs.append(int(f[~yt].sum()))
        res[str(K)] = dict(caught_mean=float(np.mean(cs)), caught_range=[min(cs), max(cs)], n_fail=int(yt.sum()),
                           fa_mean=float(np.mean(fs)), fa_range=[min(fs), max(fs)], n_good=int((~yt).sum()))
        print(name, K, res[str(K)], flush=True)
    return res
out = {"Handover Toyota HSR": curve("HSR", h_feats(np.arange(len(HY)), ["ft", "joint"]), HY, np.arange(len(HY)))}
for p in sorted(glob.glob(CELLS + "/*.npz")):
    z = np.load(p); lab = os.path.basename(p)[:-4]
    out[f"DROID {lab}"] = curve(lab, np.nan_to_num(z["X"]), ~z["success"].astype(bool), z["scene"])
json.dump(out, open(CELLS + "/label_curve.json", "w"), indent=1, default=float); print("saved")
