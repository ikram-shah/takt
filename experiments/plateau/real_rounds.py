# real_rounds.py <round> — Lane A (real data) rounds, dev only: 5-fold within cell, cuts at 1% and 5% from the training folds'
# out-of-fold good runs. Cells: REASSEMBLE non-exam (r7 structure), Handover HSR, DROID unsealed labs. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, glob
ROUND = sys.argv[1]; _a = sys.argv; sys.argv = ["percell.py"]
exec(open("experiments/overnight/cross_check.py").read().split("def generic(")[0]); sys.argv = _a; RN = ROUND
CFG = json.load(open(f"experiments/plateau/real_rounds/{RN}.json")); TS = (0.01, 0.05); G6P = ROOT + "/plateau"; os.makedirs(G6P, exist_ok=True)
def cuts(g): s = np.sort(g); return {t: s[k_conf(len(s), t) - 1] for t in TS}
class Bag:
    def __init__(s, n): s.m = [HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced", random_state=k) for k in range(n)]; s.n = n
    def fit(s, X, y):
        for k, m in enumerate(s.m): i = np.random.default_rng(k).choice(len(y), len(y)) if s.n > 1 else np.arange(len(y)); m.fit(X[i], y[i])
        return s
    def predict_proba(s, X): return np.mean([m.predict_proba(X) for m in s.m], 0)
def generic(X, y, groups, bag=1):
    fl = {t: np.zeros(len(y), bool) for t in TS}
    for a, b in GroupKFold(5).split(X, y, groups):
        oof = np.zeros(len(a))
        for ia, ib in GroupKFold(3).split(a, y[a], groups[a]): oof[ib] = Bag(bag).fit(X[a][ia], y[a][ia]).predict_proba(X[a][ib])[:, 1]
        sb = Bag(bag).fit(X[a], y[a]).predict_proba(X[b])[:, 1]; c = cuts(oof[~y[a]])
        for t in TS: fl[t][b] = sb > c[t]
    return fl
def reassemble(rich):
    global G3
    G3 = json.load(open("experiments/goal06/rounds/r2.json"))["R"]["model"]
    if rich: G3 = dict(G3, fuse=[dict(x, rich=True) for x in G3["fuse"]])
    if CFG.get("R", {}).get("chronos"): G3 = dict(G3, fuse=[dict(x, chronos=True) for x in G3["fuse"]])
    rows = np.where(~TEST)[0]; rec = M.file.to_numpy()[rows]; fl = {t: np.zeros(len(M), bool) for t in TS}
    for a, b in GroupKFold(5).split(rows, Y[rows], rec):
        A, B = rows[a], rows[b]; good = Y[A] == 0; iL, iP = np.zeros(len(A)), np.zeros(len(A))
        for ia, ib in GroupKFold(3).split(A, Y[A], M.file.to_numpy()[A]):
            iL[ib] = fit_pred(G3, 1.0, A[ia], A[ib]); iP[ib] = p_score(A[ia], A[ib], PO, PV, Y, VERB)
        bL, bP = fit_pred(G3, 1.0, A, B), p_score(A, B, PO, PV, Y, VERB)
        fa_ = np.maximum(pct(iL[good], iL), pct(iP[good], iP)); fb = np.maximum(pct(iL[good], bL), pct(iP[good], bP)); c = cuts(fa_[good])
        for t in TS: fl[t][B] = fb > c[t]
    return rows, {t: v[rows] for t, v in fl.items()}
res = {}; cells = CFG.get("cells", ["R", "H", "D"])
def rec(name, y, fl):
    res[name] = {str(t): dict(caught=int(fl[t][y].sum()), n_fail=int(y.sum()), flagged=int(fl[t][~y].sum()), n_good=int((~y).sum())) for t in TS}
    print(RN, name, {t: (v["caught"], v["n_fail"], v["flagged"], v["n_good"]) for t, v in res[name].items()}, flush=True)
if "R" in cells:
    rows, f = reassemble(CFG.get("R", {}).get("rich", False)); rec("REASSEMBLE non-exam", Y[rows].astype(bool), f)
if "H" in cells:
    Xh = h_feats(np.arange(len(HY)), ["ft", "joint"])
    if CFG.get("H", {}).get("rich"):
        Fh, Th = HX[:, :, 0:3], HX[:, :, 3:6]
        Xh = np.hstack([Xh, rich_traces([Fh[:, :, i] for i in range(3)] + [Th[:, :, i] for i in range(3)] + [np.linalg.norm(Fh, axis=2), np.linalg.norm(Th, axis=2)])])
    if CFG.get("H", {}).get("chronos"): Xh = np.hstack([Xh, np.load(ROOT + "/chronos_hsr.npy")])
    rec("Handover Toyota HSR", HY, generic(Xh, HY, np.arange(len(HY)), CFG.get("H", {}).get("bag", 1)))
if "D" in cells:
    for p in sorted(glob.glob(ROOT + "/cells_all/*.npz")):
        z = np.load(p); lab = os.path.basename(p)[:-4]; y = ~z["success"].astype(bool)
        rec(f"DROID {lab}", y, generic(np.nan_to_num(z["X"]), y, z["scene"], CFG.get("D", {}).get("bag", 1)))
json.dump(res, open(f"{G6P}/{RN}.json", "w"), indent=1)
# keep rule (locked): at 1%, touched cells: none lower, >= 1 higher, realised FA rise <= 0.2 pt
sp = f"{G6P}/state.json"; st = json.load(open(sp)) if os.path.exists(sp) else None
if st is None: keep, why = True, "baseline"
else:
    b = st["best"]; diffs = {c: (res[c]["0.01"]["caught"] - b[c]["0.01"]["caught"], res[c]["0.01"]["flagged"] / res[c]["0.01"]["n_good"] - b[c]["0.01"]["flagged"] / b[c]["0.01"]["n_good"]) for c in res}
    keep = all(d[0] >= 0 for d in diffs.values()) and any(d[0] > 0 for d in diffs.values()) and all(d[1] <= 0.002 for d in diffs.values()); why = diffs
if keep: newbest = dict((st or {}).get("best", {}), **res)
else: newbest = st["best"]
json.dump(dict(best=newbest, log=(st or {}).get("log", []) + [dict(round=RN, kept=keep, why=str(why))]), open(sp, "w"), indent=1)
print(RN, "KEPT" if keep else "reverted", why, flush=True)
