# sim_rounds_v2.py <round> — SIMULATION v2 rounds (dev only). Keep rule v2: known-type CV caught + unseen-type leave-one-type-out caught
# at the 1% point (cut at 0.9%). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, os, json, math, time, numpy as np
ROUND = sys.argv[1]; _a = sys.argv; sys.argv = ["sim_rounds.py", "s1"]
src = open("experiments/plateau/sim/sim_rounds.py").read().split("cfg = json.load(")[0].replace('D = np.load("runs/g4/sim/dev.npz")', 'D = np.load("runs/g4/sim/dev_v2.npz")')
exec(src); sys.argv = _a; RN = ROUND
TAP = D["tap"]; CUT1 = 0.009; TS = {"1%": CUT1, "5%": 0.05}
def tap_feats():
    fz, z, fx = TAP[:, :, 0], TAP[:, :, 1], TAP[:, :, 2]; cols = []
    for v in (fz, fx): cols += [v.max(1), v.mean(1), v.std(1), np.percentile(v, 75, 1), np.argmax(v, 1) / v.shape[1]]
    slope = np.array([np.polyfit(z[i], fz[i], 1)[0] for i in range(len(fz))]); cols += [slope, (fz > 1.0).mean(1)]
    return np.column_stack(cols)
def build(cfg):
    F = FEATS[cfg["feats"]](X3)
    if cfg.get("tap"): F = np.hstack([F, tap_feats()])
    return F
SPLITCONF = False
def run_cv(F, y, train_mask=None):
    fl = {k: np.zeros(len(y), bool) for k in TS}
    for a, b in StratifiedKFold(5, shuffle=True, random_state=0).split(F, y):
        if train_mask is not None: a = a[train_mask[a]]
        if SPLITCONF:   # split-conformal: same model scores for the cut and for the test fold
            r = np.random.default_rng(0); cal = np.zeros(len(a), bool); g = np.where(~y[a])[0]; cal[r.choice(g, int(0.2 * len(g)), replace=False)] = True
            fit = a[~cal]; ca = a[cal]; mdl = gbm().fit(F[fit], y[fit]); sb = mdl.predict_proba(F[b])[:, 1]; sc = np.sort(mdl.predict_proba(F[ca])[:, 1])
            if NOV:
                gf = fit[~y[fit]]; nb = novelty(F[gf], F[b]); nc = np.sort(novelty(F[gf], F[ca]))
                for k, t in TS.items(): fl[k][b] = (sb > sc[k_conf(len(sc), t * SPLIT) - 1]) | (nb > nc[k_conf(len(nc), t * (1 - SPLIT)) - 1])
            else:
                for k, t in TS.items(): fl[k][b] = sb > sc[k_conf(len(sc), t) - 1]
            continue
        oof, onv = np.zeros(len(a)), np.zeros(len(a))
        for ia, ib in StratifiedKFold(3, shuffle=True, random_state=0).split(a, y[a]):
            oof[ib] = gbm().fit(F[a][ia], y[a][ia]).predict_proba(F[a][ib])[:, 1]
            if NOV: onv[ib] = novelty(F[a][ia][~y[a][ia]], F[a][ib])
        ga = ~y[a]; sb = gbm().fit(F[a], y[a]).predict_proba(F[b])[:, 1]
        if NOV:
            nb = novelty(F[a][ga], F[b]); gs, gn = np.sort(oof[ga]), np.sort(onv[ga])
            for k, t in TS.items(): fl[k][b] = (sb > gs[k_conf(len(gs), t * SPLIT) - 1]) | (nb > gn[k_conf(len(gn), t * (1 - SPLIT)) - 1])
        else:
            g = np.sort(oof[ga])
            for k, t in TS.items(): fl[k][b] = sb > g[k_conf(len(g), t) - 1]
    return fl
cfg = json.load(open(f"experiments/plateau/sim/rounds_v2/{RN}.json")); NOV = bool(cfg.get("novelty")); SPLIT = cfg.get("split", 1.0); BAG = 1; SPLITCONF = bool(cfg.get("splitconf"))
t0 = time.time(); F = build(cfg); types = [m for m in np.unique(mode) if m != "success"]; res = dict(round=RN, cfg=cfg)
fl = run_cv(F, y); res["known"] = {k: dict(caught=int(f[y].sum()), n_fail=int(y.sum()), flagged=int(f[~y].sum()), n_good=int((~y).sum()),
                                           by_type={str(m): int(f[mode == m].sum()) for m in types}) for k, f in fl.items()}
un = {k: {} for k in TS}; un_fa = {k: [] for k in TS}
for m in types:
    f = run_cv(F, y, train_mask=(mode != m))
    for k in TS: un[k][str(m)] = int(f[k][mode == m].sum()); un_fa[k].append(int(f[k][~y].sum()))
res["unseen"] = {k: dict(caught=int(sum(un[k].values())), n_fail=int(y.sum()), by_type=un[k], flagged_mean=float(np.mean(un_fa[k])), n_good=int((~y).sum())) for k in TS}
res["score_1pct"] = res["known"]["1%"]["caught"] + res["unseen"]["1%"]["caught"]; res["secs"] = round(time.time() - t0)
sp = "runs/g4/sim/state_v2.json"; st = json.load(open(sp)) if os.path.exists(sp) else None
fa_ok = res["known"]["1%"]["flagged"] / res["known"]["1%"]["n_good"] < 0.01 and res["unseen"]["1%"]["flagged_mean"] / res["unseen"]["1%"]["n_good"] < 0.01
if st is None: keep, why = True, "baseline"
else:
    b = st["best"]; per = [(res["known"]["1%"]["by_type"][m] - b["known"]["1%"]["by_type"][m]) / 2000 for m in map(str, types)] + \
                         [(res["unseen"]["1%"]["by_type"][m] - b["unseen"]["1%"]["by_type"][m]) / 2000 for m in map(str, types)]
    keep = res["score_1pct"] > b["score_1pct"] and fa_ok and min(per) >= -0.02; why = dict(score=(res["score_1pct"], b["score_1pct"]), fa_ok=fa_ok, worst_type_change=round(min(per), 4))
res["kept"] = keep; json.dump(dict(best=res if keep else st["best"], log=(st or {}).get("log", []) + [dict(round=RN, score=res["score_1pct"], kept=keep)]), open(sp, "w"), indent=1, default=float)
json.dump(res, open(f"runs/g4/sim/{RN}.json", "w"), indent=1, default=float)
for k in TS: print(f"SIM {RN} {k}: known {res['known'][k]['caught']}/8000 @ {res['known'][k]['flagged']}/32000 {res['known'][k]['by_type']} | unseen {res['unseen'][k]['caught']}/8000 {res['unseen'][k]['by_type']} @ ~{res['unseen'][k]['flagged_mean']:.0f}/32000")
print(f"SIM {RN}: score {res['score_1pct']} | {'KEPT' if keep else 'reverted'} {why} | {res['secs']}s", flush=True)
