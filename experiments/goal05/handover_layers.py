# handover_layers.py — Goal 05: layered checks on Handover with per-cell (per-robot) recalibration from N good runs.
# Rules locked in DECISIONS.md (goal05): variant chosen on VAL (highest mean catch at N=20 with val FA <= 6%), reported on TEST.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import json, math, numpy as np
exec(open("experiments/goal04/g4lib.py").read())
SP = ("train", "val", "test")
H = {s: np.load(f"{ROOT}/handover/{s}.npz") for s in SP}
J = {s: np.load(f"{ROOT}/handover2/{s}.npz", allow_pickle=True) for s in SP}
for s in SP:  # align joint trials to wrench trials by name
    jp = dict(zip(J[s]["names"], J[s]["X"])); missing = [n for n in H[s]["names"] if n not in jp]
    assert not missing, (s, missing[:3])

def hfeat_ft(Xw, dur):
    s = np.zeros((len(Xw), 128, 22), np.float32); s[:, :, :6] = Xw; cols = []
    for v in series(s, ["ft"]).values(): cols += stats_of(v)
    return np.hstack([np.stack(cols, 1), dur[:, None]])
FT = dict(groups=["ft"], dur=True); gm = gbm().fit(build_X(FT, 1.0, dev), Y[dev])
def hverb(task): return np.stack([(np.char.startswith(task.astype(str), "human to robot") & (v == "pick")) |
                                  (np.char.startswith(task.astype(str), "robot to human") & (v == "place")) for v in VERBS], 1).astype(float)
LS = {s: gm.predict_proba(np.hstack([hfeat_ft(H[s]["X"], H[s]["dur"])[:, :-1], hverb(H[s]["task"]), H[s]["dur"][:, None]]))[:, 1] for s in SP}

def r_raw(s, idx):
    X = H[s]["X"][idx]; Fn, Tn = np.linalg.norm(X[:, :, 0:3], axis=2), np.linalg.norm(X[:, :, 3:6], axis=2)
    jx = [J[s]["X"][list(J[s]["names"]).index(n)] for n in H[s]["names"][idx]]; nj = jx[0].shape[1] // 2
    jx = np.stack(jx)
    up = np.column_stack([Fn.max(1), Tn.max(1), H[s]["dur"][idx], jx[:, :, :nj].max(1), np.abs(jx[:, :, nj:]).max(1)])
    lo = jx[:, :, :nj].min(1)
    return up, lo

def o_raw(s, idx):
    X = H[s]["X"][idx]; end = X[:, -13:, :].mean(1)
    return np.column_stack([end[:, 0:3], np.linalg.norm(end[:, 0:3], axis=1), np.linalg.norm(end[:, 3:6], axis=1), end[:, 0:3] - X[:, :13, 0:3].mean(1)])

def robust(x):
    med = np.median(x, 0); mad = np.median(np.abs(x - med), 0); return med, 1.4826 * mad + 1e-3 * np.abs(med) + 1e-6

def layer_raw(layer, cal_s, cal_idx, s, idx):
    """raw anomaly score of trials (s, idx) given calibration good runs (cal_s, cal_idx)"""
    if layer == "L": return LS[s][idx]
    if layer == "R":
        (cu, cl), (u, l) = r_raw(cal_s, cal_idx), r_raw(s, idx); (mu, su), (ml, sl) = robust(cu), robust(cl)
        return np.hstack([(u - mu) / su, (ml - l) / sl]).max(1)
    co, o = o_raw(cal_s, cal_idx), o_raw(s, idx); out = np.zeros(len(idx))
    tasks_c, tasks = H[cal_s]["task"][cal_idx], H[s]["task"][idx]
    for t in set(tasks):
        g = co[tasks_c == t] if (tasks_c == t).sum() >= 5 else co
        med, sc = robust(g); m = tasks == t; out[m] = np.abs((o[m] - med) / sc).max(1)
    return out

VARIANTS = {"L": ["L"], "L+R": ["L", "R"], "L+O": ["L", "O"], "L+O+R": ["L", "O", "R"]}
def k_conf(n): return min(n, math.ceil((n + 1) * 0.95))

def run(variant, split, N, draws=50, seed=0):
    out = []
    for robot in np.unique(H["train"]["robot"]):
        pool = np.where((H["train"]["robot"] == robot) & (H["train"]["outcome"] == 0))[0]
        ev = np.where(H[split]["robot"] == robot)[0]; ye = H[split]["outcome"][ev] != 0
        if len(pool) < N: out.append(dict(robot=str(robot), skipped=f"pool {len(pool)} < N {N}")); continue
        r = np.random.default_rng(seed)
        for d in range(draws if len(pool) > N else 1):
            c = r.choice(pool, N, replace=False); pc, pe = [], []
            for layer in VARIANTS[variant]:
                loo = np.array([layer_raw(layer, "train", np.delete(c, i), "train", c[i:i + 1])[0] for i in range(N)])
                pc.append(np.array([(np.delete(loo, i) < loo[i]).mean() for i in range(N)]))   # LOO percentile of each calibration run
                full = layer_raw(layer, "train", c, split, ev); pe.append((loo[None, :] < full[:, None]).mean(1))
            fc, fe = np.max(pc, 0), np.max(pe, 0); cut = np.sort(fc)[k_conf(N) - 1]
            out.append(dict(robot=str(robot), draw=d, flags=fe > cut, y=ye, ev=ev))
    return out

exec("def summarize" + open("experiments/goal04/item3.py").read().split("def summarize", 1)[1].split("res = dict(pools")[0])  # summarize, boot_trials
res = dict(pools={str(rb): int(((H["train"]["robot"] == rb) & (H["train"]["outcome"] == 0)).sum()) for rb in np.unique(H["train"]["robot"])})
res["val"] = {v: {str(N): summarize(run(v, "val", N)) for N in (10, 20, 50)} for v in VARIANTS}
for v in VARIANTS: print("val", v, {N: (round(res['val'][v][N].get('catch', -1), 3), round(res['val'][v][N].get('fa', -1), 3)) for N in res['val'][v]}, flush=True)
ok = [v for v in VARIANTS if res["val"][v]["20"].get("fa", 1) <= 0.06]
chosen = max(ok, key=lambda v: (res["val"][v]["20"]["catch"], -len(VARIANTS[v]))) if ok else "L"
res["chosen"] = chosen; res["rule_met"] = bool(ok); print("chosen", chosen, bool(ok), flush=True)
res["test"] = {}
for v in VARIANTS:
    res["test"][v] = {}
    for N in (10, 20, 50):
        o = run(v, "test", N); s = summarize(o)
        if "catch" in s: s["catch_ci_trials"], s["fa_ci_trials"] = boot_trials(o)
        res["test"][v][str(N)] = s
    print("test", v, "(chosen)" if v == chosen else "(not selected)", {N: (round(res['test'][v][N].get('catch', -1), 3), round(res['test'][v][N].get('fa', -1), 3)) for N in res['test'][v]}, flush=True)
json.dump(res, open(OUT + "/g5_handover.json", "w"), indent=1, default=float); print("saved")
