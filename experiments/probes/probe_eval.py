# probe_eval.py — fail-fast score of each new-modality feature family on the r2 checker's DEV misses.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
#
# Probe set (recordings extracted so far): r2's missed dev failures + good runs of the same verbs from all-good chains.
# Per family: HistGBM on [family features + verb one-hot], out-of-fold by part (GroupKFold), cut at 5% false alarms
# on the out-of-fold good scores; report misses caught (all / place / first-in-chain) and AUROC.
# References: "base" = r2's own inputs trained the same way (lift must beat this); "null" = labels shuffled within verb.
import glob, json, os, sys
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
sys.path.insert(0, os.path.dirname(__file__))
from probe_lib import M, Y, VERB, OBJ, CHAIN, SEGI, VOH, R2, build_X, make_templates

FA = 0.05
flags = np.load("runs/probes/r2_dev_flags5.npy")
miss_ids = {m["id"] for m in json.load(open("runs/probes/baseline_misses.json"))["misses"]}
first = {m["id"]: m["first_in_chain"] for m in json.load(open("runs/probes/baseline_misses.json"))["misses"]}

feats = {}
for p in sorted(glob.glob("runs/probes/feat/*.npz")):
    d = np.load(p)
    for i, sid in enumerate(d["ids"]):
        feats[str(sid)] = {k: d[k][i] for k in ("ft_fine", "grip", "pose", "hand_audio", "hama1_audio", "hand_video")}
FAMS = {"ft_fine": ["ft_fine"], "grip": ["grip"], "pose": ["pose"], "audio": ["hand_audio", "hama1_audio"], "video": ["hand_video"]}

idx = {sid: i for i, sid in enumerate(M.id)}
recs = {s.split("/")[0] for s in feats}
good_chain = {c for c in np.unique(CHAIN) if Y[CHAIN == c].sum() == 0}
rows = [i for i in range(len(M)) if M.file[i] in recs and M.id[i] in feats and
        (M.id[i] in miss_ids or (Y[i] == 0 and CHAIN[i] in good_chain))]
rows = np.array(rows); yy = np.array([M.id[i] in miss_ids for i in rows]).astype(int)
mv = set(VERB[rows][yy == 1]); keep = np.isin(VERB[rows], list(mv)); rows, yy = rows[keep], yy[keep]   # goods of the misses' verbs
groups = OBJ[rows]; nf = min(5, len(set(groups)))

# base: r2's inputs (both fused configs), templates from all dev goods of these rows' fold-free pool (r2 features)
base = np.hstack([build_X(c, rows, make_templates(rows[yy == 0], c)) for c in R2["fuse"]])
def fam_X(names):
    return np.hstack([np.stack([feats[M.id[i]][n] for i in rows]) for n in names] + [VOH[rows]])

def oof(X, y, seed=0):
    s = np.zeros(len(y))
    for a, b in GroupKFold(nf).split(X, y, groups):
        m = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.05, class_weight="balanced", random_state=seed)
        s[b] = m.fit(X[a], y[a]).predict_proba(X[b])[:, 1]
    return s

def score(X, y):
    s = oof(X, y); thr = np.quantile(s[y == 0], 1 - FA); hit = (s > thr) & (y == 1)
    pl = np.array([VERB[i] == "place" for i in rows]); fi = np.array([first.get(M.id[i], False) for i in rows])
    return dict(caught=int(hit.sum()), n=int(y.sum()), place=f"{int((hit & pl).sum())}/{int((pl & (y == 1)).sum())}",
                early=f"{int((hit & fi).sum())}/{int((fi & (y == 1)).sum())}", auroc=round(float(roc_auc_score(y, s)), 3),
                good_fa=round(float(((s > thr) & (y == 0)).sum() / (y == 0).sum()), 3))

rng = np.random.default_rng(0)
def null_rate(X, y, n=5):
    c = []
    for k in range(n):
        yp = y.copy()
        for v in set(VERB[rows]):   # shuffle within verb so the verb one-hot carries no label information
            m = VERB[rows] == v; yp[m] = rng.permutation(yp[m])
        s = oof(X, yp, seed=k); thr = np.quantile(s[yp == 0], 1 - FA); c.append(((s > thr) & (yp == 1)).sum() / yp.sum())
    return round(float(np.mean(c)), 3)

res = {"probe_set": dict(recordings=len(recs), misses=int(yy.sum()), goods=int((yy == 0).sum()), parts=len(set(groups)), folds=nf)}
res["base(r2 inputs)"] = score(base, yy)
for fam, names in FAMS.items():
    Xf = fam_X(names)
    res[fam] = score(Xf, yy)
    res[fam + "+base"] = score(np.hstack([base, Xf]), yy)
res["null(shuffled, base)"] = {"caught_frac": null_rate(base, yy)}
print(json.dumps(res, indent=1))
json.dump(res, open(f"runs/probes/probe_eval_{len(recs)}rec.json", "w"), indent=1)
