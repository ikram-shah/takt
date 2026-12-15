# percell.py — per-cell proof (protocol locked in DECISIONS.md 2026-12-07 before scoring). Post-exam; new splits only.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, math, glob
_a = sys.argv; sys.argv = ["loop.py", "r0"]
exec(open("experiments/goal06/loop.py").read().split("# ---------------- run ----------------")[0]); sys.argv = _a
from sklearn.model_selection import GroupShuffleSplit, KFold
SEED = 20261207; NS = (20, 50, 100); DRAWS = 20; CELLS = OUT_CELLS = ROOT + "/cells"
def k_conf(n, t): return min(n, math.ceil((n + 1) * (1 - t)))
def rz_raw(up, lo, cu, cl):
    def z(x, ref):
        med = np.median(ref, 0); sc = 1.4826 * np.median(np.abs(ref - med), 0) + 1e-3 * np.abs(med) + 1e-6; return (x - med) / sc
    return np.hstack([z(up, cu), -z(lo, cl)]).max(1)

def run_cell(name, X, up, lo, y, groups):
    """X: supervised features; up/lo: good-runs-only rule features; y: True = failure; groups: split groups"""
    tr, te = next(GroupShuffleSplit(1, test_size=0.3, random_state=SEED).split(X, y, groups))
    oof = np.zeros(len(tr))   # out-of-fold scores on the train split (calibration must not be in-sample)
    for a, b in KFold(3, shuffle=True, random_state=0).split(tr): oof[b] = gbm().fit(X[tr][a], y[tr][a]).predict_proba(X[tr][b])[:, 1]
    ste = gbm().fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]; yt = y[te]; good_tr = np.where(~y[tr])[0]
    res = dict(cell=name, n_train=int(len(tr)), n_train_fail=int(y[tr].sum()), n_train_good=int((~y[tr]).sum()),
               n_test_fail=int(yt.sum()), n_test_good=int((~yt).sum()), auroc_test=float(roc_auc_score(yt, ste)), byN={})
    rng = np.random.default_rng(SEED); avgflag = {}
    for N in NS:
        if len(good_tr) < N: res["byN"][str(N)] = f"skipped: train pool has {len(good_tr)} good runs"; continue
        per_t = {t: [] for t in FA_TARGETS}; base5 = []
        for d in range(DRAWS):
            c = rng.choice(good_tr, N, replace=False); cal = np.sort(oof[c])
            for t in FA_TARGETS: per_t[t].append(ste > cal[k_conf(N, t) - 1])
            if N == 50:   # good-runs-only baseline (exam DROID method) on the same calibration runs, LOO cut
                cu, cl = up[tr][c], lo[tr][c]
                loo = np.sort([rz_raw(cu[i:i + 1], cl[i:i + 1], np.delete(cu, i, 0), np.delete(cl, i, 0))[0] for i in range(N)])
                base5.append(rz_raw(up[te], lo[te], cu, cl) > loo[k_conf(N, 0.05) - 1])
        out = {}
        for t in FA_TARGETS:
            F = np.array(per_t[t]); cc = F[:, yt].sum(1); ff = F[:, ~yt].sum(1)
            out[str(t)] = dict(caught_mean=float(cc.mean()), caught_range=[int(cc.min()), int(cc.max())], n_fail=int(yt.sum()),
                               fa_mean=float(ff.mean()), fa_range=[int(ff.min()), int(ff.max())], n_good=int((~yt).sum()),
                               catch_ci=list(boot_rate(F.mean(0)[yt] > 0.5)))
        res["byN"][str(N)] = out
        if N == 50:
            Fs, Fb = np.array(per_t[0.05]).mean(0), np.array(base5).mean(0); gte = groups[te]; ug = np.unique(gte); r = np.random.default_rng(1); dl = []
            for _ in range(2000):
                gs = r.choice(ug, len(ug)); idx = np.concatenate([np.where(gte == g)[0] for g in gs]); m = yt[idx]
                if m.sum(): dl.append(Fs[idx][m].mean() - Fb[idx][m].mean())
            res["vs_good_runs_only_N50_5pct"] = dict(checker_caught=float(Fs[yt].sum()), baseline_caught=float(Fb[yt].sum()),
                checker_fa=float(Fs[~yt].sum()), baseline_fa=float(Fb[~yt].sum()), delta_catch=float(np.mean(dl)),
                delta_ci=[float(np.quantile(dl, .025)), float(np.quantile(dl, .975))],
                fa_rate=float(Fs[~yt].mean()), proved=bool(np.quantile(dl, .025) > 0 and Fs[~yt].mean() <= 0.06))
    return res

out = {}
# ---- Handover HSR cell (r7's HSR model = in-domain F/T + joint stats)
Xh = h_feats(np.arange(len(HY)), ["ft", "joint"])
Fn, Tn = np.linalg.norm(HX[:, :, 0:3], axis=2), np.linalg.norm(HX[:, :, 3:6], axis=2)
uph = np.column_stack([Fn.max(1), Tn.max(1), HD, HJ[:, :, :NJ].max(1), np.abs(HJ[:, :, NJ:]).max(1)]); loh = HJ[:, :, :NJ].min(1)
out["Handover Toyota HSR"] = run_cell("Handover Toyota HSR", Xh, uph, loh, HY, np.arange(len(HY)))
print(json.dumps(out["Handover Toyota HSR"], default=float)[:600], flush=True)
# ---- DROID non-exam lab cells
for p in sorted(glob.glob(CELLS + "/*.npz")):
    z = np.load(p); lab = os.path.basename(p)[:-4]; y = ~z["success"].astype(bool)
    out[f"DROID {lab}"] = run_cell(f"DROID {lab}", np.nan_to_num(z["X"]), z["up"], z["lo"], y, z["scene"])
    print(lab, json.dumps(out[f"DROID {lab}"], default=float)[:600], flush=True)
json.dump(out, open(CELLS + "/percell_result.json", "w"), indent=1, default=float); print("saved")
