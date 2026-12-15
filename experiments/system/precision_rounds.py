# precision_rounds.py — stage 2 of the precision push: threshold rules over the stored nested-CV scores (non-sealed data only).
# Every threshold, model choice and calibration is fitted on INNER (training-fold) scores only, then applied to the outer test fold.
# Target: pooled sent-to-person < 30% of steps with let-through <= 0.83% of failures (a target from a withdrawn sealed pass, used only as a
# target number). Gain = fewer pooled hand-offs at let-through <= 0.83%. Stops after two rounds in a row without gain.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core
from precision_push import DS, cfgs, INC_DROID, load, as_dict, rank_avg, crc_pass, frozen_rule, precision_fail, tally
from sklearn.isotonic import IsotonicRegression
ALPHA = 0.008; TARGET_LT = 9 / 1085; OUT = "experiments/system/reports/precision_push"; os.makedirs(OUT, exist_ok=True)
def inc_name(ds): return "inc" if not ds.startswith("droid") else INC_DROID[ds]
def decide(D, tp_tf):   # tp_tf: {fold: (t_pass, t_fail)}
    dec = np.zeros(len(D["y"]), int)
    for i, (tp, tf) in tp_tf.items():
        b = D["fold"] == i; tp = min(tp, tf); dec[b & (D["score"] <= tp)] = 1; dec[b & (D["score"] > tf)] = -1
    return dec
def per_fold(D, fn):
    y = D["y"].astype(bool); return {i: fn(D["inner"][i][1], y[D["inner"][i][0]]) for i in range(5)}
def best_by_inner_auc(ds):
    """per fold, the config with the highest inner (training-fold out-of-fold) AUC — model choice inside training folds only"""
    Z = {n: as_dict(load(ds, n)) for n in cfgs(ds)}; y = Z[next(iter(Z))]["y"]; base = Z[next(iter(Z))]
    score = np.zeros(len(y)); inner = {}; chosen = {}
    for i in range(5):
        a = base["inner"][i][0]; n = max(Z, key=lambda k: core.auc(y[a], Z[k]["inner"][i][1]) or 0); chosen[i] = n
        b = base["fold"] == i; score[b] = Z[n]["score"][b]; inner[i] = (a, Z[n]["inner"][i][1])
    return dict(score=score, fold=base["fold"], y=y, inner=inner), chosen
def ensemble(ds): return rank_avg([load(ds, n) for n in cfgs(ds)])
ROUNDS = []
def run_round(name, desc, build, rule):
    parts, per = [], {}
    for ds in DS:
        D = build(ds); dec = decide(D, per_fold(D, rule)); parts.append((dec, D["y"])); per[ds] = tally(dec, D["y"])
    P = tally(np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts]))
    ROUNDS.append(dict(round=name, desc=desc, pooled=P, per_dataset=per)); return P
def rule_frozen(si, yi): return frozen_rule(si, yi)
def rule_crc_beta(si, yi): return crc_pass(si[yi], ALPHA), core.cut_at(si[~yi], core.TS["1%"])
def rule_crc_prec(si, yi): return crc_pass(si[yi], ALPHA), precision_fail(si, yi, 0.95)
B_INC = lambda ds: as_dict(load(ds, inc_name(ds)))
B_BEST = lambda ds: best_by_inner_auc(ds)[0]
run_round("R0", "baseline: incumbent recipe, today's frozen rule (1% fail cut; commit at the q-quantile with <= 2% training failures passed)", B_INC, rule_frozen)
run_round("R1", "incumbent recipe; commit by conformal risk control on training failures (alpha 0.8%); fail cut 1% (as frozen)", B_INC, rule_crc_beta)
run_round("R2", "incumbent recipe; CRC commit (alpha 0.8%); fail cut = lowest threshold keeping training rejection precision >= 95%", B_INC, rule_crc_prec)
run_round("R3", "per-fold model choice by inner AUC (features: F/T stats, timing, gripper, post-window, Chronos, camera crop where recorded); CRC commit; precision-95 fail", B_BEST, rule_crc_prec)
run_round("R4", "rank-average ensemble of all configs per dataset; CRC commit; precision-95 fail", ensemble, rule_crc_prec)
# R5: pooled rule on per-dataset isotonic-calibrated scores (calibration and pooled thresholds from training folds only)
def run_pooled(name, desc, build, alpha=ALPHA, prec=0.95):
    Ds = {ds: build(ds) for ds in DS}; parts, per = [], {}
    cal = {ds: {} for ds in DS}; pin_f, pin_all, pin_y = {i: [] for i in range(5)}, {i: [] for i in range(5)}, {i: [] for i in range(5)}
    for ds, D in Ds.items():
        y = D["y"].astype(bool)
        for i in range(5):
            a, si = D["inner"][i]; iso = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(si, y[a]); cal[ds][i] = iso
            p = iso.predict(si); pin_all[i].append(p); pin_y[i].append(y[a])
    thr = {}
    for i in range(5):
        p = np.concatenate(pin_all[i]); yy = np.concatenate(pin_y[i]); fs = np.sort(p[yy]); k = int(np.floor((len(fs) + 1) * alpha))
        tp = -np.inf if k < 1 else fs[k - 1] - 1e-12
        order = np.argsort(-p); tpc = np.cumsum(yy[order]); n = np.arange(1, len(yy) + 1); ok = np.where(tpc / n >= prec)[0]
        tf = 1.0 if not len(ok) else float(p[order][ok[-1]]) - 1e-12; thr[i] = (min(tp, tf), tf)
    for ds, D in Ds.items():
        dec = np.zeros(len(D["y"]), int)
        for i in range(5):
            b = D["fold"] == i; p = cal[ds][i].predict(D["score"][b]); tp, tf = thr[i]; d = np.zeros(b.sum(), int); d[p <= tp] = 1; d[p > tf] = -1; dec[b] = d
        parts.append((dec, D["y"])); per[ds] = tally(dec, D["y"])
    P = tally(np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts]))
    ROUNDS.append(dict(round=name, desc=desc, pooled=P, per_dataset=per)); return P
run_pooled("R5", "R3 models; per-dataset isotonic calibration; ONE pooled CRC commit threshold (alpha 0.8% over all failures) and pooled precision-95 fail", B_BEST)
run_pooled("R6", "R4 ensembles; per-dataset isotonic calibration; pooled CRC commit (alpha 0.8%) and pooled precision-95 fail", ensemble)
run_pooled("R7", "R6 with the fail side relaxed to precision >= 90% (more steps rejected, fewer hand-offs)", ensemble, prec=0.90)
# gain bookkeeping
best = None; streak = 0
for r in ROUNDS:
    P = r["pooled"]; ok = P["let_through"][0] / P["let_through"][1] <= TARGET_LT; hp = P["to_person"][0] / P["to_person"][1]
    r["meets_let_through"] = ok; r["to_person_rate"] = round(hp, 4)
    gain = ok and (best is None or hp < best["to_person_rate"] - 1e-9)
    r["gain"] = bool(gain); streak = 0 if gain else streak + 1; r["no_gain_streak"] = streak
    if gain: best = r
json.dump(dict(rounds=ROUNDS, best=best["round"] if best else None), open(f"{OUT}/rounds.json", "w"), indent=1, default=float)
for r in ROUNDS:
    P = r["pooled"]; print(r["round"], "let-through", P["let_through"][:2], "to person", P["to_person"][:2], f"({r['to_person_rate']:.3f})", "good committed", P["good_committed"][:2],
          "rejected", P["rejected"][0], "rej-precision", P["reject_precision"][:2], "meets LT", r["meets_let_through"], "gain", r["gain"], flush=True)
print("BEST", best["round"] if best else None)
