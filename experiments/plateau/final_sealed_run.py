# final_sealed_run.py --sim-round sN --droid-bag K — the ONE final sealed run for both plateau lanes (protocol locked in
# DECISIONS.md 2026-12-07). Refuses to run twice. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, os, json, math, time, hashlib, argparse, numpy as np
from sklearn.model_selection import StratifiedKFold, GroupKFold, GroupShuffleSplit
ap = argparse.ArgumentParser(); ap.add_argument("--sim-round", required=True); ap.add_argument("--droid-bag", type=int, default=1); A = ap.parse_args()
S = "runs/g4/sealed"; marker = f"{S}/FINAL_RUN.done"
assert not os.path.exists(marker), "the final sealed run has already happened"
man = json.load(open(f"{S}/MANIFEST.json"))
for f, h in man["files"].items(): assert hashlib.sha256(open(f"{S}/{f}", "rb").read()).hexdigest() == h, f"sealed file changed: {f}"
open(marker, "w").write(time.ctime() + f" sim={A.sim_round} droid_bag={A.droid_bag}")
OUT = {}; TS = (0.01, 0.05)
def k_conf(n, t): return min(n, math.ceil((n + 1) * (1 - t)))
def bci(f, g=None, n=2000):
    r = np.random.default_rng(0)
    if g is None: return [float(np.quantile([r.choice(f, len(f)).mean() for _ in range(n)], q)) for q in (.025, .975)]
    ug = np.unique(g); by = {k: np.where(g == k)[0] for k in ug}; v = []
    for _ in range(n): i = np.concatenate([by[k] for k in r.choice(ug, len(ug))]); v.append(f[i].mean() if len(i) else np.nan)
    return [float(np.nanquantile(v, .025)), float(np.nanquantile(v, .975))]

# ================= Lane B: SIMULATION =================
sys.argv = ["sim_rounds.py", A.sim_round]
src = open("experiments/plateau/sim/sim_rounds.py").read().split("cfg = json.load(")[0]; exec(src)
cfg = json.load(open(f"experiments/plateau/sim/rounds/{A.sim_round}.json")); NOV = bool(cfg.get("novelty")); SPLIT = cfg.get("split"); BAG = int(cfg.get("bag", 1))
Fd = FEATS[cfg["feats"]](X3); yd = y
T = np.load(f"{S}/sim_test.npz"); Xt, yt, mt, nt = T["X"], T["fail"], T["mode"], T["noise"]
dur = T["dur"]; Ft = FEATS[cfg["feats"]](Xt)                                     # FEATS reads the global dur
oof = np.zeros(len(yd))
for a, b in StratifiedKFold(5, shuffle=True, random_state=0).split(Fd, yd): oof[b] = gbm().fit(Fd[a], yd[a]).predict_proba(Fd[b])[:, 1]
st = gbm().fit(Fd, yd).predict_proba(Ft)[:, 1]; g = np.sort(oof[~yd]); res = {}
for t in TS:
    f = st > g[k_conf(len(g), t) - 1]
    res[str(t)] = dict(caught=int(f[yt].sum()), n_fail=int(yt.sum()), catch_ci=bci(f[yt]), flagged=int(f[~yt].sum()), n_good=int((~yt).sum()), fa_ci=bci(f[~yt]),
                       by_mode={str(m): f"{int(f[mt == m].sum())}/{int((mt == m).sum())}" for m in np.unique(mt) if m != "success"},
                       seen=f"{int(f[np.isin(mt, ['half_seated', 'misaligned', 'dropped'])].sum())}/{int(np.isin(mt, ['half_seated', 'misaligned', 'dropped']).sum())}",
                       unseen=f"{int(f[np.isin(mt, ['jammed', 'slip'])].sum())}/{int(np.isin(mt, ['jammed', 'slip']).sum())}")
OUT["SIMULATION_sealed"] = dict(round=A.sim_round, cfg=cfg, n=int(len(yt)), **res)
print("SIMULATION sealed:", json.dumps(OUT["SIMULATION_sealed"], default=float), flush=True)

# ================= Lane A: sealed DROID labs =================
from sklearn.ensemble import HistGradientBoostingClassifier
class Bag:
    def __init__(s, n): s.m = [HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced", random_state=k) for k in range(n)]; s.n = n
    def fit(s, X, y):
        for k, m in enumerate(s.m): i = np.random.default_rng(k).choice(len(y), len(y)) if s.n > 1 else np.arange(len(y)); m.fit(X[i], y[i])
        return s
    def predict_proba(s, X): return np.mean([m.predict_proba(X) for m in s.m], 0)
import glob
dev_labs = [np.load(p) for p in sorted(glob.glob("runs/g4/cells_all/*.npz"))]
Xpool = np.nan_to_num(np.concatenate([z["X"] for z in dev_labs])); ypool = np.concatenate([~z["success"].astype(bool) for z in dev_labs])
pooled_model = Bag(A.droid_bag).fit(Xpool, ypool)
for lab in ("ILIAD", "IPRL"):
    z = np.load(f"{S}/{lab}.npz"); X = np.nan_to_num(z["X"]); yy = ~z["success"].astype(bool); sc = z["scene"]
    tr, te = next(GroupShuffleSplit(1, test_size=0.3, random_state=20261207).split(X, yy, sc)); r = {}
    # (1) PRIMARY per-cell recipe
    o = np.zeros(len(tr))
    for a, b in GroupKFold(5).split(tr, yy[tr], sc[tr]): o[b] = Bag(A.droid_bag).fit(X[tr][a], yy[tr][a]).predict_proba(X[tr][b])[:, 1]
    s1 = Bag(A.droid_bag).fit(X[tr], yy[tr]).predict_proba(X[te])[:, 1]; gg = np.sort(o[~yy[tr]])
    # (2) SECONDARY: pooled dev-lab model, cut from 50 good runs of the 70% part
    s2 = pooled_model.predict_proba(X[te])[:, 1]; cal = np.sort(pooled_model.predict_proba(X[tr][~yy[tr]][np.random.default_rng(20261207).choice((~yy[tr]).sum(), 50, replace=False)])[:, 1])
    yt2 = yy[te]
    for name, s, gref in (("per_cell", s1, gg), ("pooled_50_good", s2, cal)):
        r[name] = {}
        for t in TS:
            f = s > gref[k_conf(len(gref), t) - 1]
            ste = sc[te]
            r[name][str(t)] = dict(caught=int(f[yt2].sum()), n_fail=int(yt2.sum()), catch_ci=bci(f[yt2], ste[yt2]), flagged=int(f[~yt2].sum()), n_good=int((~yt2).sum()), fa_ci=bci(f[~yt2], ste[~yt2]))
    OUT[f"DROID_sealed_{lab}"] = dict(n_test=int(len(te)), test_scenes=int(len(np.unique(sc[te]))), **r)
    print(lab, json.dumps(OUT[f"DROID_sealed_{lab}"], default=float), flush=True)
json.dump(OUT, open(f"{S}/final_result.json", "w"), indent=1, default=float); print("saved")
