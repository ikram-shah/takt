# final_sealed_run_v2.py — the ONE plateau v2 final run (protocol in DECISIONS.md 2026-12-07/08). Refuses to run twice.
# SIMULATION: v2 config (rich + verify tap + split-conformal) on runs/g4/sealed_v2/sim_v2_test.npz.
# REAL: fresh DROID AUTOLab/REAL/WEIRD/RAD (non-exam episodes), per-cell recipe on a 70/30 scene split + pooled-model variant.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, os, json, math, time, hashlib, glob, numpy as np
from sklearn.model_selection import StratifiedKFold, GroupKFold, GroupShuffleSplit
from sklearn.ensemble import HistGradientBoostingClassifier
D2 = "runs/g4/sealed_v2"; marker = f"{D2}/FINAL_RUN.done"
assert not os.path.exists(marker), "the v2 final sealed run has already happened"
for mf in ("MANIFEST.json", "SIM_MANIFEST.json"):
    m = json.load(open(f"{D2}/{mf}")); files = m.get("files", m)
    for f, h in files.items(): assert hashlib.sha256(open(f"{D2}/{f}", "rb").read()).hexdigest() == h, f"sealed file changed: {f}"
open(marker, "w").write(time.ctime())
TS = {"1%": 0.009, "5%": 0.05}; OUT = {}
def k_conf(n, t): return min(n, math.ceil((n + 1) * (1 - t)))
def bci(f, g=None, n=2000):
    r = np.random.default_rng(0)
    if g is None: return [float(np.quantile([r.choice(f, len(f)).mean() for _ in range(n)], q)) for q in (.025, .975)]
    ug = np.unique(g); by = {k: np.where(g == k)[0] for k in ug}; v = []
    for _ in range(n): i = np.concatenate([by[k] for k in r.choice(ug, len(ug))]); v.append(f[i].mean() if len(i) else np.nan)
    return [float(np.nanquantile(v, .025)), float(np.nanquantile(v, .975))]

# ================= SIMULATION =================
_a = sys.argv; sys.argv = ["sim_rounds_v2.py", "v2"]
src = open("experiments/plateau/sim/sim_rounds_v2.py").read().split("cfg = json.load(open(f\"experiments/plateau/sim/rounds_v2/{RN}.json\"))")[0]; exec(src); sys.argv = _a
cfg = json.load(open("experiments/plateau/sim/rounds_v2/v2.json")); BAG = 1
Fd = build(cfg); yd = y
T = np.load(f"{D2}/sim_v2_test.npz"); X3, TAP, dur = T["X"], T["tap"], T["dur"]; Ft = build(cfg); yt, mt = T["fail"], T["mode"]
r = np.random.default_rng(0); cal = np.zeros(len(yd), bool); g = np.where(~yd)[0]; cal[r.choice(g, int(0.2 * len(g)), replace=False)] = True
mdl = gbm().fit(Fd[~cal], yd[~cal]); sc = np.sort(mdl.predict_proba(Fd[cal])[:, 1]); st = mdl.predict_proba(Ft)[:, 1]; res = {}
seen, unseen = ["half_seated", "misaligned", "dropped", "popped"], ["jammed", "slip"]
for k, t in TS.items():
    f = st > sc[k_conf(len(sc), t) - 1]
    res[k] = dict(caught=int(f[yt].sum()), n_fail=int(yt.sum()), catch_ci=bci(f[yt]), flagged=int(f[~yt].sum()), n_good=int((~yt).sum()), fa_ci=bci(f[~yt]),
                  by_type={str(m): f"{int(f[mt == m].sum())}/{int((mt == m).sum())}" for m in seen + unseen},
                  seen=f"{int(f[np.isin(mt, seen)].sum())}/{int(np.isin(mt, seen).sum())}", unseen=f"{int(f[np.isin(mt, unseen)].sum())}/{int(np.isin(mt, unseen).sum())}")
OUT["SIMULATION_sealed_v2"] = dict(cfg=cfg, n=int(len(yt)), **res); print("SIMULATION sealed v2:", json.dumps(OUT["SIMULATION_sealed_v2"], default=float), flush=True)

# ================= REAL: fresh DROID sealed labs =================
def gbm2(): return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced", random_state=0)
dev_labs = [np.load(p) for p in sorted(glob.glob("runs/g4/cells_all/*.npz"))]
pooled = gbm2().fit(np.nan_to_num(np.concatenate([z["X"] for z in dev_labs])), np.concatenate([~z["success"].astype(bool) for z in dev_labs]))
pool_fl = {k: {"c": [], "f": []} for k in TS}
for lab in ("AUTOLab", "REAL", "WEIRD", "RAD"):
    z = np.load(f"{D2}/{lab}.npz"); X = np.nan_to_num(z["X"]); yy = ~z["success"].astype(bool); scn = z["scene"]
    tr, te = next(GroupShuffleSplit(1, test_size=0.3, random_state=20261208).split(X, yy, scn)); yt2 = yy[te]; ste = scn[te]; out = {}
    o = np.zeros(len(tr))
    for a, b in GroupKFold(5).split(tr, yy[tr], scn[tr]): o[b] = gbm2().fit(X[tr][a], yy[tr][a]).predict_proba(X[tr][b])[:, 1]
    s1 = gbm2().fit(X[tr], yy[tr]).predict_proba(X[te])[:, 1]; gg = np.sort(o[~yy[tr]])
    s2 = pooled.predict_proba(X[te])[:, 1]; cal2 = np.sort(pooled.predict_proba(X[tr][~yy[tr]][np.random.default_rng(20261208).choice((~yy[tr]).sum(), 50, replace=False)])[:, 1])
    for name, s, ref in (("per_cell", s1, gg), ("pooled_50_good", s2, cal2)):
        out[name] = {}
        for k, t in TS.items():
            f = s > ref[k_conf(len(ref), t) - 1]
            out[name][k] = dict(caught=int(f[yt2].sum()), n_fail=int(yt2.sum()), catch_ci=bci(f[yt2], ste[yt2]), flagged=int(f[~yt2].sum()), n_good=int((~yt2).sum()), fa_ci=bci(f[~yt2], ste[~yt2]))
            if name == "per_cell": pool_fl[k]["c"].append(f[yt2]); pool_fl[k]["f"].append(f[~yt2])
    OUT[f"DROID_sealed_v2_{lab}"] = dict(n_test=int(len(te)), test_scenes=int(len(np.unique(ste))), **out); print(lab, json.dumps(OUT[f"DROID_sealed_v2_{lab}"], default=float), flush=True)
OUT["DROID_sealed_v2_pooled_per_cell"] = {k: dict(caught=int(np.concatenate(v["c"]).sum()), n_fail=int(len(np.concatenate(v["c"]))), catch_ci=bci(np.concatenate(v["c"])),
                                                  flagged=int(np.concatenate(v["f"]).sum()), n_good=int(len(np.concatenate(v["f"])))) for k, v in pool_fl.items()}
print("POOLED", OUT["DROID_sealed_v2_pooled_per_cell"])
json.dump(OUT, open(f"{D2}/final_result_v2.json", "w"), indent=1, default=float); print("saved")
