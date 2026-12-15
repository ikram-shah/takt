# cross_check.py — score every labelled failure on disk (exam excluded, Kinova sealed) with a checker that never trained on it.
# 5-fold within each cell, grouped; cut at 5% false alarms from the training folds' out-of-fold good runs (conformal).
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, glob
_a = sys.argv; sys.argv = ["percell.py"]
exec(open("experiments/overnight/percell.py").read().split("out = {}")[0]); sys.argv = _a
sys.path.insert(0, "experiments/probes"); from p_layer import p_score
T5 = 0.05

def oof_cut(scores_good):
    s = np.sort(scores_good); return s[k_conf(len(s), T5) - 1]

def generic(name, X, y, groups, inner_groups=True):
    flags = np.zeros(len(y), bool); scores = np.zeros(len(y))
    for a, b in GroupKFold(5).split(X, y, groups):
        oof = np.zeros(len(a))
        for ia, ib in GroupKFold(3).split(a, y[a], groups[a]): oof[ib] = gbm().fit(X[a][ia], y[a][ia]).predict_proba(X[a][ib])[:, 1]
        scores[b] = gbm().fit(X[a], y[a]).predict_proba(X[b])[:, 1]; flags[b] = scores[b] > oof_cut(oof[~y[a]])
    return flags, scores

def reassemble():
    """r7 = G3 learned checker + post-step gripper layer P, max-percentile fused; all non-exam segments; folds by recording"""
    global G3
    G3 = json.load(open("experiments/goal06/rounds/r2.json"))["R"]["model"]
    rows = np.where(~TEST)[0]; rec = M.file.to_numpy()[rows]; flags = np.zeros(len(M), bool)
    for a, b in GroupKFold(5).split(rows, Y[rows], rec):
        A, B = rows[a], rows[b]; good = Y[A] == 0
        iL, iP = np.zeros(len(A)), np.zeros(len(A))
        for ia, ib in GroupKFold(3).split(A, Y[A], M.file.to_numpy()[A]):
            iL[ib] = fit_pred(G3, 1.0, A[ia], A[ib]); iP[ib] = p_score(A[ia], A[ib], PO, PV, Y, VERB)
        bL, bP = fit_pred(G3, 1.0, A, B), p_score(A, B, PO, PV, Y, VERB)
        fa_ = np.maximum(pct(iL[good], iL), pct(iP[good], iP)); fb = np.maximum(pct(iL[good], bL), pct(iP[good], bP))
        flags[B] = fb > oof_cut(fa_[good])
    return rows, flags

def summ(name, y, flags, groups, through=None):
    """counts first; CIs by bootstrap over groups"""
    ug = np.unique(groups); by = {g: np.where(groups == g)[0] for g in ug}; r = np.random.default_rng(0); bc, bf = [], []
    for _ in range(1000):
        idx = np.concatenate([by[g] for g in r.choice(ug, len(ug))]); yy = y[idx]
        bc.append(flags[idx][yy].mean()); bf.append(flags[idx][~yy].mean())
    d = dict(cell=name, failures=int(y.sum()), caught=int(flags[y].sum()), through=int(y.sum() - flags[y].sum()) if through is None else int(through),
             successes=int((~y).sum()), false_alarms=int(flags[~y].sum()), catch=float(flags[y].mean()), catch_ci=[float(np.quantile(bc, .025)), float(np.quantile(bc, .975))],
             fa=float(flags[~y].mean()), fa_ci=[float(np.quantile(bf, .025)), float(np.quantile(bf, .975))])
    print(json.dumps(d), flush=True); return d, (y, flags, groups)

out, raw = {}, {}
rows, fR = reassemble(); yR = Y[rows].astype(bool)
_, caught, _ = chain_eval({"x": fR[rows]}, rows); thr = sum(1 for v in caught.values() if not v)   # bad parts through = not flagged at that step or later in its part chain
out["REASSEMBLE non-exam"], raw["R"] = summ("REASSEMBLE non-exam (r7)", yR, fR[rows], M.file.to_numpy()[rows], through=thr)
out["REASSEMBLE non-exam"]["step_level_through"] = int(yR.sum() - fR[rows][yR].sum())
Xh = h_feats(np.arange(len(HY)), ["ft", "joint"]); fH, _ = generic("HSR", Xh, HY, np.arange(len(HY)))
out["Handover Toyota HSR"], raw["H"] = summ("Handover Toyota HSR (r2 HSR model)", HY, fH, np.arange(len(HY)))
for p in sorted(glob.glob(CELLS + "/*.npz")):
    z = np.load(p); lab = os.path.basename(p)[:-4]; y = ~z["success"].astype(bool); fD, _ = generic(lab, np.nan_to_num(z["X"]), y, z["scene"])
    out[f"DROID {lab}"], raw[lab] = summ(f"DROID {lab} (per-cell model)", y, fD, z["scene"])
# pooled: stratified bootstrap (each cell resampled by its own groups, then summed)
r = np.random.default_rng(1); bc, bf = [], []
cells = list(raw.values())
for _ in range(1000):
    c = f = nf = ns = 0
    for y, fl, g in cells:
        ug = np.unique(g); by = {k: np.where(g == k)[0] for k in ug}; idx = np.concatenate([by[k] for k in r.choice(ug, len(ug))])
        c += fl[idx][y[idx]].sum(); nf += y[idx].sum(); f += fl[idx][~y[idx]].sum(); ns += (~y[idx]).sum()
    bc.append(c / nf); bf.append(f / ns)
F = sum(d["failures"] for d in out.values()); C = sum(d["caught"] for d in out.values()); S = sum(d["successes"] for d in out.values()); FA = sum(d["false_alarms"] for d in out.values())
out["POOLED"] = dict(failures=F, caught=C, through=sum(d["through"] for d in out.values()), successes=S, false_alarms=FA, catch=C / F,
                     catch_ci=[float(np.quantile(bc, .025)), float(np.quantile(bc, .975))], fa=FA / S, fa_ci=[float(np.quantile(bf, .025)), float(np.quantile(bf, .975))])
print("POOLED", json.dumps(out["POOLED"], default=float))
json.dump(out, open(CELLS + "/cross_check.json", "w"), indent=1, default=float); print("saved")
