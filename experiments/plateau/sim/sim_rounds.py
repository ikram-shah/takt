# sim_rounds.py <round> — Lane B (SIMULATION) checker rounds, dev only (5-fold CV + leave-one-failure-type-out).
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, math, time, numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import StratifiedKFold
RN = sys.argv[1]; D = np.load("runs/g4/sim/dev.npz"); X3, y, mode, noise, dur = D["X"], D["fail"], D["mode"], D["noise"], D["dur"]
def st(v):
    d = np.abs(np.diff(v, axis=1)); return [v.max(1), v.min(1), v.mean(1), v.std(1), v[:, 0], v[:, -1], d.max(1)]
def feats_base(X):
    cols = []
    ser = [X[:, :, j] for j in range(X.shape[2])] + [np.linalg.norm(X[:, :, 0:3], axis=2), np.linalg.norm(X[:, :, 3:6], axis=2)]
    for v in ser: cols += st(v)
    return np.column_stack(cols + [dur])
def feats_rich(X):
    base = feats_base(X); cols = []
    ser = [X[:, :, j] for j in range(X.shape[2])] + [np.linalg.norm(X[:, :, 0:3], axis=2)]
    for v in ser:
        q = np.percentile(v, [10, 25, 50, 75, 90], axis=1); cols += list(q)
        f = np.abs(np.fft.rfft(v - v.mean(1, keepdims=True), axis=1)); cols += [f[:, 1:4].sum(1), f[:, 4:12].sum(1), f[:, 12:32].sum(1), f[:, 32:].sum(1)]
        cols += [np.argmax(v, 1) / v.shape[1], np.argmin(v, 1) / v.shape[1]]
        for a, b in ((0, 32), (32, 64), (64, 96), (96, 128)): cols += [v[:, a:b].mean(1), v[:, a:b].std(1)]
        dd = np.diff(v, axis=1); cols += [np.sort(dd, 1)[:, -3:].mean(1), np.sort(dd, 1)[:, :3].mean(1)]
    return np.column_stack([base] + cols)
FEATS = {"base": feats_base, "rich": feats_rich}
BAG = 1
class Bag:
    def __init__(s): s.m = [HistGradientBoostingClassifier(max_iter=400, learning_rate=0.06, class_weight="balanced", random_state=k) for k in range(BAG)]
    def fit(s, X, y):
        for k, m in enumerate(s.m):
            i = np.random.default_rng(k).choice(len(y), len(y), replace=True) if BAG > 1 else np.arange(len(y)); m.fit(X[i], y[i])
        return s
    def predict_proba(s, X): return np.mean([m.predict_proba(X) for m in s.m], 0)
def gbm(): return Bag()
def k_conf(n, t): return min(n, math.ceil((n + 1) * (1 - t)))
def novelty(Fg, Fx, topk=5):
    """good-runs-only score: mean of the top-k robust |z| of the features vs the good training cycles"""
    med = np.median(Fg, 0); sc = 1.4826 * np.median(np.abs(Fg - med), 0) + 1e-9
    z = np.abs((Fx - med) / sc); return np.sort(z, 1)[:, -topk:].mean(1)
def pct(ref, x): r = np.sort(ref); return np.searchsorted(r, x, side="left") / len(r)
NOV = False; SPLIT = None
def cv(F, y, idx_tr_mask=None, test_mask=None, ts=(0.01, 0.05)):
    """5-fold; cuts from the training folds' out-of-fold good-run scores. Optional: train only on rows in idx_tr_mask.
    With NOV: max-percentile fusion of the supervised score and a good-runs-only novelty score."""
    fl = {t: np.zeros(len(y), bool) for t in ts}; sc = np.zeros(len(y))
    for a, b in StratifiedKFold(5, shuffle=True, random_state=0).split(F, y):
        if idx_tr_mask is not None: a = a[idx_tr_mask[a]]
        oof = np.zeros(len(a)); onv = np.zeros(len(a))
        for ia, ib in StratifiedKFold(3, shuffle=True, random_state=0).split(a, y[a]):
            oof[ib] = gbm().fit(F[a][ia], y[a][ia]).predict_proba(F[a][ib])[:, 1]
            if NOV: onv[ib] = novelty(F[a][ia][~y[a][ia]], F[a][ib])
        sb = gbm().fit(F[a], y[a]).predict_proba(F[b])[:, 1]; ga = ~y[a]; gbm_b = sb.copy()
        if NOV:
            nb = novelty(F[a][ga], F[b]); fo = np.maximum(pct(oof[ga], oof), pct(onv[ga], onv)); sb = np.maximum(pct(oof[ga], sb), pct(onv[ga], nb)); g = np.sort(fo[ga])
        else: g = np.sort(oof[ga])
        sc[b] = sb
        if SPLIT:   # budget split: supervised at SPLIT x t, novelty at (1 - SPLIT) x t; flag if either fires
            gs, gn = np.sort(oof[ga]), np.sort(onv[ga]); ss = gbm_b; nn = nb
            for t in ts: fl[t][b] = (ss > gs[k_conf(len(gs), t * SPLIT) - 1]) | (nn > gn[k_conf(len(gn), t * (1 - SPLIT)) - 1])
            continue
        for t in ts: fl[t][b] = sb > g[k_conf(len(g), t) - 1]
    return fl, sc
def ci(f):
    r = np.random.default_rng(0); return [float(np.quantile([r.choice(f, len(f)).mean() for _ in range(1000)], q)) for q in (.025, .975)]
cfg = json.load(open(f"experiments/plateau/sim/rounds/{RN}.json")); NOV = bool(cfg.get("novelty")); SPLIT = cfg.get("split"); BAG = int(cfg.get("bag", 1)); t0 = time.time(); F = FEATS[cfg["feats"]](X3); res = dict(round=RN, cfg=cfg)
fl, sc = cv(F, y)
for t in (0.01, 0.05):
    f = fl[t]; res[f"cv_{t}"] = dict(caught=int(f[y].sum()), n_fail=int(y.sum()), catch_ci=ci(f[y]), flagged=int(f[~y].sum()), n_good=int((~y).sum()), fa_ci=ci(f[~y]),
                                     by_mode={m: f"{int(f[mode == m].sum())}/{int((mode == m).sum())}" for m in np.unique(mode) if m != "success"},
                                     by_noise={nz: f"{int(f[y & (noise == nz)].sum())}/{int((y & (noise == nz)).sum())}" for nz in np.unique(noise)})
# leave-one-failure-type-out: train without type m (its rows never in training), score type m
lo = {}
for m in [x for x in np.unique(mode) if x != "success"]:
    f, _ = cv(F, y, idx_tr_mask=(mode != m)); lo[m] = {str(t): f"{int(f[t][mode == m].sum())}/{int((mode == m).sum())}" for t in (0.01, 0.05)}
res["leave_one_type_out"] = lo; res["secs"] = round(time.time() - t0)
json.dump(res, open(f"runs/g4/sim/{RN}.json", "w"), indent=1, default=float)
for t in ("0.01", "0.05"):
    r = res[f"cv_{t}"]; print(f"SIM {RN} @{t}: caught {r['caught']}/{r['n_fail']} [{r['catch_ci'][0]:.3f}-{r['catch_ci'][1]:.3f}] flagged {r['flagged']}/{r['n_good']} | {r['by_mode']} | {r['by_noise']}")
print(f"SIM {RN} leave-one-type-out:", lo, f"{res['secs']}s")
