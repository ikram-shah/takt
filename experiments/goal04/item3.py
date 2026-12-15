# item3.py — Goal 04 item 3: calibrate the checker on a NEW robot from good runs only (Handover dataset).
# Protocol, fixed before any Handover result of this script was seen:
#  * per robot (Toyota HSR, Kinova Gen3): calibration pool = SUCCESSFUL trials of that robot from the TRAIN split;
#    N in {10, 20, 50} drawn at random, 50 draws each (fewer draws if the pool is smaller than N: reported).
#  * method selection on the VAL split (labels used only there): pick the method with the highest mean catch at N=20
#    over both robots among methods whose mean realised false-alarm rate on val is <= 6%.
#  * the chosen method is then reported on the TEST split (151 trials), every N; the other methods are listed as
#    "not selected" for transparency.
#  * cut = conformal: the k-th smallest calibration score, k = ceil((N+1)*0.95) (capped at N), calibration scores
#    leave-one-out for the one-class models (fit on N-1, score the held-out run), so the cut is not in-sample.
# Methods: recal (REASSEMBLE F/T GBM score, new cut only), maha/iforest on full F/T stats (56 + duration) or compact
# (|F|,|T| stats + duration = 15). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import json, math, numpy as np
from sklearn.covariance import LedoitWolf
from sklearn.ensemble import IsolationForest
exec(open("experiments/goal04/g4lib.py").read())
H = {s: np.load(f"{ROOT}/handover/{s}.npz") for s in ("train", "val", "test")}

def hfeat(Xw, dur, groups):
    s = np.zeros((len(Xw), Xw.shape[1], 22), np.float32); s[:, :, :6] = Xw
    cols = []
    for v in series(s, groups).values(): cols += stats_of(v)
    return np.hstack([np.stack(cols, 1), dur[:, None]])
FEAT = {sp: {"full": hfeat(H[sp]["X"], H[sp]["dur"], ["ft"]), "compact": hfeat(H[sp]["X"], H[sp]["dur"], ["ftn"])} for sp in H}

# REASSEMBLE-trained F/T GBM (the Goal 02 transfer model), scores for every Handover trial
FT = dict(groups=["ft"], dur=True)
gm = gbm().fit(build_X(FT, 1.0, dev), Y[dev])
def hverb(task): return np.stack([(np.char.startswith(task.astype(str), "human to robot") & (v == "pick")) |
                                  (np.char.startswith(task.astype(str), "robot to human") & (v == "place")) for v in VERBS], 1).astype(float)
REC = {sp: gm.predict_proba(np.hstack([FEAT[sp]["full"][:, :-1], hverb(H[sp]["task"]), FEAT[sp]["full"][:, -1:]]))[:, 1] for sp in H}

def k_conf(n): return min(n, math.ceil((n + 1) * 0.95))

def one_class(kind, Xc, Xe):
    """fit on calibration successes Xc; return (LOO calibration scores, eval scores); higher = more anomalous"""
    mu, sd = Xc.mean(0), Xc.std(0) + 1e-9
    def fit_score(A, B):
        A, B = (A - mu) / sd, (B - mu) / sd
        if kind == "maha":
            lw = LedoitWolf().fit(A); d = B - lw.location_; return np.einsum("ij,jk,ik->i", d, lw.precision_, d)
        f = IsolationForest(n_estimators=200, random_state=0).fit(A); return -f.score_samples(B)
    loo = np.array([fit_score(np.delete(Xc, i, 0), Xc[i:i + 1])[0] for i in range(len(Xc))])
    return loo, fit_score(Xc, Xe)

METHODS = ["recal", "maha_full", "maha_compact", "iforest_full", "iforest_compact"]
def run(method, split, N, draws=50, seed=0):
    out = []
    for robot in np.unique(H["train"]["robot"]):
        pool = np.where((H["train"]["robot"] == robot) & (H["train"]["outcome"] == 0))[0]
        ev = np.where(H[split]["robot"] == robot)[0]; ye = (H[split]["outcome"][ev] != 0)
        nd = draws if len(pool) > N else 1
        if len(pool) < N: out.append(dict(robot=str(robot), skipped=f"pool {len(pool)} < N {N}")); continue
        r = np.random.default_rng(seed)
        for d in range(nd):
            c = r.choice(pool, N, replace=False)
            if method == "recal":
                cal, sc = REC["train"][c], REC[split][ev]
            else:
                kind, fs = method.split("_"); cal, sc = one_class(kind, FEAT["train"][fs][c], FEAT[split][fs][ev])
            cut = np.sort(cal)[k_conf(N) - 1]; fl = sc > cut
            out.append(dict(robot=str(robot), draw=d, flags=fl, y=ye, ev=ev))
    return out

def summarize(out):
    rs = [o for o in out if "flags" in o]
    if not rs: return dict(skipped=[o.get("skipped") for o in out])
    catch = [o["flags"][o["y"]].mean() for o in rs]; fa = [o["flags"][~o["y"]].mean() for o in rs]
    # pooled over robots per draw index
    pooled = {}
    for o in rs: pooled.setdefault(o["draw"], []).append(o)
    pc = [np.concatenate([o["flags"][o["y"]] for o in g]).mean() for g in pooled.values()]
    pf = [np.concatenate([o["flags"][~o["y"]] for o in g]).mean() for g in pooled.values()]
    by = {}
    for rb in sorted({o["robot"] for o in rs}):
        g = [o for o in rs if o["robot"] == rb]
        by[rb] = dict(catch=float(np.mean([o["flags"][o["y"]].mean() for o in g])), fa=float(np.mean([o["flags"][~o["y"]].mean() for o in g])),
                      n_fail=int(g[0]["y"].sum()), n_succ=int((~g[0]["y"]).sum()), draws=len(g))
    return dict(catch=float(np.mean(pc)), catch_draw_range=[float(np.quantile(pc, .025)), float(np.quantile(pc, .975))],
                fa=float(np.mean(pf)), fa_draw_range=[float(np.quantile(pf, .025)), float(np.quantile(pf, .975))], by_robot=by,
                skipped=[o.get("skipped") for o in out if "skipped" in o])

def boot_trials(out, n=1000):
    """CI of the draw-averaged pooled catch / FA, resampling evaluation trials"""
    rs = [o for o in out if "flags" in o]; ev_all = np.unique(np.concatenate([o["ev"] for o in rs]))
    r = np.random.default_rng(1); cs, fs = [], []
    for _ in range(n):
        w = np.bincount(r.choice(len(ev_all), len(ev_all)), minlength=len(ev_all)); wmap = dict(zip(ev_all, w))
        c_num = c_den = f_num = f_den = 0.0
        for o in rs:
            ww = np.array([wmap[e] for e in o["ev"]])
            c_num += (ww * o["flags"] * o["y"]).sum(); c_den += (ww * o["y"]).sum()
            f_num += (ww * o["flags"] * ~o["y"]).sum(); f_den += (ww * ~o["y"]).sum()
        cs.append(c_num / c_den); fs.append(f_num / f_den)
    return [float(np.quantile(cs, .025)), float(np.quantile(cs, .975))], [float(np.quantile(fs, .025)), float(np.quantile(fs, .975))]

res = dict(pools={str(rb): int(((H["train"]["robot"] == rb) & (H["train"]["outcome"] == 0)).sum()) for rb in np.unique(H["train"]["robot"])},
           splits={sp: dict(n=int(len(H[sp]["outcome"])), fail=int((H[sp]["outcome"] != 0).sum())) for sp in H})
print("pools", res["pools"], "splits", res["splits"], flush=True)
# baseline: the frozen Goal 02 cut (no calibration) on test, for reference
fz = REC["test"] > 0.70; yt = H["test"]["outcome"] != 0
res["frozen_goal02_cut_test"] = dict(catch=float(fz[yt].mean()), fa=float(fz[~yt].mean()), auroc=float(roc_auc_score(yt, REC["test"])))
# selection on val
res["val"] = {m: {str(N): summarize(run(m, "val", N)) for N in (10, 20, 50)} for m in METHODS}
for m in METHODS: print("val", m, {N: (round(res['val'][m][N].get('catch', -1), 3), round(res['val'][m][N].get('fa', -1), 3)) for N in res['val'][m]}, flush=True)
ok = [m for m in METHODS if res["val"][m]["20"].get("fa", 1) <= 0.06]
chosen = max(ok, key=lambda m: res["val"][m]["20"]["catch"]) if ok else min(METHODS, key=lambda m: res["val"][m]["20"].get("fa", 1))
res["chosen"] = chosen; res["chosen_rule_met"] = bool(ok); print("chosen", chosen, "rule met", bool(ok), flush=True)
# test
res["test"] = {}
for m in METHODS:
    res["test"][m] = {}
    for N in (10, 20, 50):
        o = run(m, "test", N); s = summarize(o)
        if "catch" in s: s["catch_ci_trials"], s["fa_ci_trials"] = boot_trials(o)
        res["test"][m][str(N)] = s
    print("test", m, "(chosen)" if m == chosen else "", {N: (round(res['test'][m][N].get('catch', -1), 3), round(res['test'][m][N].get('fa', -1), 3)) for N in res['test'][m]}, flush=True)
json.dump(res, open(OUT + "/item3.json", "w"), indent=1, default=float)
print("saved")
