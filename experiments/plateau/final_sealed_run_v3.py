# final_sealed_run_v3.py --droid-bag K — the ONE plateau v3 final run. Refuses to run twice.
# SIMULATION: v2 checker, cut RE-SET from N good cycles of the cell's own (high) noise level (N = 200 primary; 50, 1000 also), sealed v3 test.
# REAL: fresh DROID v3 labs, per-cell recipe on a 70/30 scene split. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, os, json, math, time, hashlib, glob, argparse, numpy as np
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.ensemble import HistGradientBoostingClassifier
ap = argparse.ArgumentParser(); ap.add_argument("--droid-bag", type=int, default=1); A = ap.parse_args()
D3 = "runs/g4/sealed_v3"; marker = f"{D3}/FINAL_RUN.done"
assert not os.path.exists(marker), "the v3 final sealed run has already happened"
for mf in ("MANIFEST.json", "SIM_MANIFEST.json"):
    if os.path.exists(f"{D3}/{mf}"):
        m = json.load(open(f"{D3}/{mf}")); files = m.get("files", m)
        for f, h in files.items(): assert hashlib.sha256(open(f"{D3}/{f}", "rb").read()).hexdigest() == h, f"sealed file changed: {f}"
open(marker, "w").write(time.ctime() + f" droid_bag={A.droid_bag}")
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
cfg = json.load(open("experiments/plateau/sim/rounds_v2/v2.json")); BAG = 1; Fd = build(cfg); yd = y
mdl = gbm().fit(Fd, yd)                                                    # the cut no longer comes from dev: it is re-set at the cell
C = np.load(f"{D3}/sim_v3_calib_good_high.npz"); X3, TAP, dur = C["X"], C["tap"], C["dur"]; s_cal = mdl.predict_proba(build(cfg))[:, 1]
T = np.load(f"{D3}/sim_v3_test.npz"); X3, TAP, dur = T["X"], T["tap"], T["dur"]; st = mdl.predict_proba(build(cfg))[:, 1]; yt, mt = T["fail"], T["mode"]
seen, unseen = ["half_seated", "misaligned", "dropped", "popped"], ["jammed", "slip"]; res = {}
for N in (200, 50, 1000):
    ref = np.sort(np.random.default_rng(20261209).choice(s_cal, N, replace=False)); res[f"N{N}"] = {}
    for k, t in TS.items():
        f = st > ref[k_conf(N, t) - 1]
        res[f"N{N}"][k] = dict(caught=int(f[yt].sum()), n_fail=int(yt.sum()), catch_ci=bci(f[yt]), flagged=int(f[~yt].sum()), n_good=int((~yt).sum()), fa_ci=bci(f[~yt]),
                               by_type={str(m): f"{int(f[mt == m].sum())}/{int((mt == m).sum())}" for m in seen + unseen},
                               unseen=f"{int(f[np.isin(mt, unseen)].sum())}/{int(np.isin(mt, unseen).sum())}")
OUT["SIMULATION_sealed_v3"] = res; print("SIMULATION sealed v3:", json.dumps(res, default=float), flush=True)
# ================= REAL: fresh DROID v3 labs =================
class Bag:
    def __init__(s, n): s.m = [HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced", random_state=k) for k in range(n)]; s.n = n
    def fit(s, X, y):
        for k, m in enumerate(s.m): i = np.random.default_rng(k).choice(len(y), len(y)) if s.n > 1 else np.arange(len(y)); m.fit(X[i], y[i])
        return s
    def predict_proba(s, X): return np.mean([m.predict_proba(X) for m in s.m], 0)
pool = {k: {"c": [], "f": [], "g": []} for k in TS}
for p in sorted(glob.glob(f"{D3}/*.npz")):
    lab = os.path.basename(p)[:-4]
    if lab.startswith("sim_"): continue
    z = np.load(p); X = np.nan_to_num(z["X"]); yy = ~z["success"].astype(bool); scn = z["scene"]
    tr, te = next(GroupShuffleSplit(1, test_size=0.3, random_state=20261209).split(X, yy, scn)); yt2 = yy[te]; ste = scn[te]
    o = np.zeros(len(tr))
    for a, b in GroupKFold(5).split(tr, yy[tr], scn[tr]): o[b] = Bag(A.droid_bag).fit(X[tr][a], yy[tr][a]).predict_proba(X[tr][b])[:, 1]
    s1 = Bag(A.droid_bag).fit(X[tr], yy[tr]).predict_proba(X[te])[:, 1]; gg = np.sort(o[~yy[tr]]); out = {}
    for k, t in TS.items():
        f = s1 > gg[k_conf(len(gg), t) - 1]
        out[k] = dict(caught=int(f[yt2].sum()), n_fail=int(yt2.sum()), catch_ci=bci(f[yt2], ste[yt2]), flagged=int(f[~yt2].sum()), n_good=int((~yt2).sum()))
        pool[k]["c"].append(f[yt2]); pool[k]["f"].append(f[~yt2])
    OUT[f"DROID_sealed_v3_{lab}"] = dict(n_test=int(len(te)), **out); print(lab, json.dumps(out, default=float), flush=True)
if pool["1%"]["c"]:
    OUT["DROID_sealed_v3_pooled"] = {k: dict(caught=int(np.concatenate(v["c"]).sum()), n_fail=int(len(np.concatenate(v["c"]))), catch_ci=bci(np.concatenate(v["c"])),
                                             flagged=int(np.concatenate(v["f"]).sum()), n_good=int(len(np.concatenate(v["f"])))) for k, v in pool.items()}
    print("DROID POOLED", OUT["DROID_sealed_v3_pooled"])
json.dump(OUT, open(f"{D3}/final_result_v3.json", "w"), indent=1, default=float); print("saved")
