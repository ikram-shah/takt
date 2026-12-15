# sim_recal_dev.py — SIMULATION dev check of the per-cell cut re-set: train v2 on LOW-noise dev cycles only, then test on MID-noise cycles
# with (a) the cut from low-noise good runs, (b) the cut re-set from N mid-noise good runs (N = 50, 200, 1000). 5-fold over mid. Counts.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, numpy as np
_a = sys.argv; sys.argv = ["sim_rounds_v2.py", "v2"]
src = open("experiments/plateau/sim/sim_rounds_v2.py").read().split("cfg = json.load(open(f\"experiments/plateau/sim/rounds_v2/{RN}.json\"))")[0]; exec(src); sys.argv = _a
cfg = json.load(open("experiments/plateau/sim/rounds_v2/v2.json")); BAG = 1; F = build(cfg)
lo, mi = np.where(noise == "low")[0], np.where(noise == "mid")[0]
r = np.random.default_rng(0); g = lo[~y[lo]]; cal = r.choice(g, int(0.2 * len(g)), replace=False); fit = np.setdiff1d(lo, cal)
mdl = gbm().fit(F[fit], y[fit]); s_cal = np.sort(mdl.predict_proba(F[cal])[:, 1]); s_mid = mdl.predict_proba(F[mi])[:, 1]; ym = y[mi]
out = {}
for k, t in {"1%": 0.009, "5%": 0.05}.items():
    f0 = s_mid > s_cal[k_conf(len(s_cal), t) - 1]; out[f"{k}_cut_from_low"] = dict(caught=int(f0[ym].sum()), n_fail=int(ym.sum()), flagged=int(f0[~ym].sum()), n_good=int((~ym).sum()))
    for N in (50, 200, 1000):
        cc = ff = 0
        for a, b in StratifiedKFold(5, shuffle=True, random_state=0).split(s_mid, ym):
            gg = a[~ym[a]]; c = np.random.default_rng(1).choice(gg, N, replace=False); ref = np.sort(s_mid[c]); fb = s_mid[b] > ref[k_conf(N, t) - 1]
            cc += fb[ym[b]].sum(); ff += fb[~ym[b]].sum()
        out[f"{k}_recal_N{N}"] = dict(caught=int(cc), n_fail=int(ym.sum()), flagged=int(ff), n_good=int((~ym).sum()))
for k, v in out.items(): print("SIM recal dev", k, v, flush=True)
json.dump(out, open("runs/g4/sim/recal_dev.json", "w"), indent=1)
