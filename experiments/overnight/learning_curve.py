# learning_curve.py — per-cell learning curve in shift terms (protocol locked in DECISIONS.md 2026-12-07). Post-exam, dev/new splits.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, glob
_a = sys.argv; sys.argv = ["percell.py"]
exec(open("experiments/overnight/percell.py").read().split("out = {}")[0]); sys.argv = _a
from scipy.optimize import curve_fit
NS_ = (50, 100, 200, 400, 700, 1000); SHIFT = 428
P_REAL = {"Handover Toyota HSR": 326 / 445, "DROID RAIL": 2961 / 8598, "DROID TRI": 1756 / 20123, "DROID RPL": 588 / 2642, "REASSEMBLE dev": 299 / 2882}
G3c = json.load(open("experiments/goal06/rounds/r2.json"))["R"]["model"]

def cut_from(oof_good):
    s = np.sort(oof_good); return s[k_conf(len(s), 0.05) - 1] if len(s) else np.inf

def point(fit_score, tr, te, y, n, reps, rng):
    flags = []
    for _ in range(reps):
        sub = rng.choice(tr, n, replace=False); ys = y[sub]
        if ys.sum() < 2 or (~ys).sum() < 3: continue
        oof = np.zeros(n)
        for a, b in KFold(3, shuffle=True, random_state=0).split(sub): oof[b] = fit_score(sub[a], sub[b])
        flags.append(fit_score(sub, te) > cut_from(oof[~ys]))
    F = np.array(flags, float); yt = y[te]; m = F.mean(0); r = np.random.default_rng(1); bc, bf = [], []
    for _ in range(1000):
        i = r.integers(0, len(te), len(te)); yy = yt[i]; bc.append(m[i][yy].mean()); bf.append(m[i][~yy].mean())
    return dict(n=n, reps=len(F), caught=float(F[:, yt].sum(1).mean()), n_fail=int(yt.sum()), flagged=float(F[:, ~yt].sum(1).mean()),
                n_good=int((~yt).sum()), catch=float(F[:, yt].mean()), catch_ci=[float(np.quantile(bc, .025)), float(np.quantile(bc, .975))],
                fa=float(F[:, ~yt].mean()), fa_ci=[float(np.quantile(bf, .025)), float(np.quantile(bf, .975))])

def shift_terms(d, p):
    q = p * (1 - d["catch"]); fs = (1 - p) * d["fa"]
    d.update(missed_per_1000=1000 * q, false_stops_per_1000=1000 * fs, reset_free=(1 - q) ** SHIFT, reset_and_stop_free=max(0.0, 1 - q - fs) ** SHIFT,
             missed_per_1000_ci=[1000 * p * (1 - d["catch_ci"][1]), 1000 * p * (1 - d["catch_ci"][0])])
    return d

def run(name, fit_score, y, groups):
    t0 = time.time(); tr, te = next(GroupShuffleSplit(1, test_size=0.3, random_state=SEED).split(np.zeros(len(y)), y, groups))
    rng = np.random.default_rng(SEED); pts = []; reps = 5
    for n in NS_:
        if n > len(tr): pts.append(dict(n=n, runs_out=f"train pool has {len(tr)} cycles")); continue
        if time.time() - t0 > 1800 and reps == 5: reps = 3; print(name, "over 30 min -> 3 resamples", flush=True)
        d = shift_terms(point(fit_score, tr, te, y, n, reps, rng), P_REAL[name]); pts.append(d)
        print(f"{name} n={n}: caught {d['caught']:.1f}/{d['n_fail']} flagged {d['flagged']:.1f}/{d['n_good']} | missed/1000 {d['missed_per_1000']:.1f} | reset-free {d['reset_free']:.3f} | {time.time()-t0:.0f}s", flush=True)
    meas = [d for d in pts if "catch" in d]; fit = None
    if len(meas) >= 3:
        x = np.array([d["n"] for d in meas], float); yv = np.array([d["catch"] for d in meas])
        try:
            (ci_, a_, b_), _ = curve_fit(lambda n, c, a, b: c - a * n ** (-b), x, yv, p0=[min(.99, yv.max() + .05), 1.0, 0.5], bounds=([0, 0, 0.01], [1, 100, 3]), maxfev=20000)
            c1000 = float(ci_ - a_ * 1000 ** (-b_)); fit = dict(c_inf=float(ci_), a=float(a_), b=float(b_), catch_at_1000=c1000,
                                                              at_1000_is_projection=bool(x.max() < 1000), largest_measured_n=int(x.max()),
                                                              shift_at_1000=shift_terms(dict(catch=c1000, fa=meas[-1]["fa"], catch_ci=[c1000, c1000]), P_REAL[name]))
        except Exception as e: fit = dict(error=str(e))
    return dict(cell=name, p_real=P_REAL[name], n_train_pool=int(len(tr)), n_test=int(len(te)), points=pts, fit=fit, secs=round(time.time() - t0))

out = {}
# REASSEMBLE dev: G3 on segments; held-out = 30% of dev recordings
Yb = Y.astype(bool)
def g3_score(a, b): return fit_pred(G3c, 1.0, dev[a], dev[b])
out["REASSEMBLE dev"] = run("REASSEMBLE dev", g3_score, Yb[dev], M.file.to_numpy()[dev])
# Handover HSR
Xh = h_feats(np.arange(len(HY)), ["ft", "joint"])
out["Handover Toyota HSR"] = run("Handover Toyota HSR", lambda a, b: gbm().fit(Xh[a], HY[a]).predict_proba(Xh[b])[:, 1], HY, np.arange(len(HY)))
for p in sorted(glob.glob(CELLS + "/*.npz")):
    z = np.load(p); lab = os.path.basename(p)[:-4]; Xd = np.nan_to_num(z["X"]); yd = ~z["success"].astype(bool)
    out[f"DROID {lab}"] = run(f"DROID {lab}", lambda a, b, Xd=Xd, yd=yd: gbm().fit(Xd[a], yd[a]).predict_proba(Xd[b])[:, 1], yd, z["scene"])
json.dump(out, open(CELLS + "/learning_curve.json", "w"), indent=1, default=float); print("saved")
