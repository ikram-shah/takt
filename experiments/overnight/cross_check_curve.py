# cross_check_curve.py — recompute the cross-check's out-of-fold scores (same folds/models/seeds as cross_check.py) and save them,
# then catch at 5/10/15/20% false-alarm cuts (cut from each training fold's out-of-fold goods, as before).
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, glob
src = open("experiments/overnight/cross_check.py").read()
exec(src.split("def generic(")[0])            # data + helpers (no cells run)
TS = (0.05, 0.10, 0.15, 0.20)
def cuts(g): s = np.sort(g); return {t: s[k_conf(len(s), t) - 1] for t in TS}
def generic(X, y, groups):
    sc, u = np.zeros(len(y)), np.zeros(len(y)); fl = {t: np.zeros(len(y), bool) for t in TS}
    for a, b in GroupKFold(5).split(X, y, groups):
        oof = np.zeros(len(a))
        for ia, ib in GroupKFold(3).split(a, y[a], groups[a]): oof[ib] = gbm().fit(X[a][ia], y[a][ia]).predict_proba(X[a][ib])[:, 1]
        sc[b] = gbm().fit(X[a], y[a]).predict_proba(X[b])[:, 1]; g = oof[~y[a]]; c = cuts(g); u[b] = pct(g, sc[b])
        for t in TS: fl[t][b] = sc[b] > c[t]
    return fl, u
def reassemble():
    global G3
    G3 = json.load(open("experiments/goal06/rounds/r2.json"))["R"]["model"]
    rows = np.where(~TEST)[0]; rec = M.file.to_numpy()[rows]; fl = {t: np.zeros(len(M), bool) for t in TS}; u = np.zeros(len(M))
    for a, b in GroupKFold(5).split(rows, Y[rows], rec):
        A, B = rows[a], rows[b]; good = Y[A] == 0; iL, iP = np.zeros(len(A)), np.zeros(len(A))
        for ia, ib in GroupKFold(3).split(A, Y[A], M.file.to_numpy()[A]):
            iL[ib] = fit_pred(G3, 1.0, A[ia], A[ib]); iP[ib] = p_score(A[ia], A[ib], PO, PV, Y, VERB)
        bL, bP = fit_pred(G3, 1.0, A, B), p_score(A, B, PO, PV, Y, VERB)
        fa_ = np.maximum(pct(iL[good], iL), pct(iP[good], iP)); fb = np.maximum(pct(iL[good], bL), pct(iP[good], bP)); c = cuts(fa_[good])
        u[B] = pct(fa_[good], fb)
        for t in TS: fl[t][B] = fb > c[t]
    return rows, {t: v[rows] for t, v in fl.items()}, u[rows]
S = {}
rows, fR, uR = reassemble(); S["REASSEMBLE non-exam"] = dict(y=Y[rows].astype(bool), fl=fR, u=uR, g=M.file.to_numpy()[rows], rows=rows)
Xh = h_feats(np.arange(len(HY)), ["ft", "joint"]); f, u = generic(Xh, HY, np.arange(len(HY))); S["Handover Toyota HSR"] = dict(y=HY, fl=f, u=u, g=np.arange(len(HY)))
for p in sorted(glob.glob(CELLS + "/*.npz")):
    z = np.load(p); lab = os.path.basename(p)[:-4]; y = ~z["success"].astype(bool); f, u = generic(np.nan_to_num(z["X"]), y, z["scene"])
    S[f"DROID {lab}"] = dict(y=y, fl=f, u=u, g=z["scene"])
np.savez_compressed(CELLS + "/cross_check_scores.npz", **{f"{k}|{f}": (v[f] if f != "fl" else np.stack([v["fl"][t] for t in TS])) for k, v in S.items() for f in ("y", "u", "g", "fl")})
for k, v in S.items(): print(k, "5% caught", int(v["fl"][0.05][v["y"]].sum()), "/", int(v["y"].sum()), "FA", int(v["fl"][0.05][~v["y"]].sum()), "/", int((~v["y"]).sum()), flush=True)
