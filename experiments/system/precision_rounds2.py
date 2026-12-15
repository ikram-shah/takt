# precision_rounds2.py — precision push round 2 (R8+). Same rules: non-sealed data, nested grouped CV, every threshold / model choice /
# budget fitted on INNER (training-fold) scores only. Appends rounds to experiments/system/reports/precision_push/rounds2.json.
#   R8  per-dataset let-through budgets: alpha_d per dataset chosen in each training fold by a small knapsack (minimise inner hand-offs
#       subject to sum_d alpha_d * F_d <= 0.8% * sum_d F_d, the conformal bound), model per fold by inner AUC (as R3), precision-95 fail.
#   R9  R8 + REASSEMBLE temporal context (previous-segment features) in the model pool.
#   R10 R9 + DROID camera streams (wrist + 2 exterior, frozen DINOv2 + light head) in the model pool.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, glob
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core
from precision_push import DS, cfgs, load, as_dict, crc_pass, precision_fail, tally, CK
OUT = "experiments/system/reports/precision_push"; TARGET_LT = 9 / 1085; GRID = [0.0, 0.004, 0.008, 0.012, 0.016, 0.024, 0.032, 0.048]
def pool_names(ds, extra):
    names = list(cfgs(ds)); key = ds.replace(":", "_")
    for n in extra:
        if os.path.exists(f"{CK}/{key}__{n}.npz"): names.append(n)
    return names
def best_by_inner_auc(ds, names):
    Z = {n: as_dict(load(ds, n)) for n in names}; base = Z[names[0]]; y = base["y"]; score = np.zeros(len(y)); inner = {}; chosen = {}
    for i in range(5):
        a = base["inner"][i][0]; n = max(Z, key=lambda k: core.auc(y[a], Z[k]["inner"][i][1]) or 0); chosen[i] = n
        b = base["fold"] == i; score[b] = Z[n]["score"][b]; inner[i] = (a, Z[n]["inner"][i][1])
    return dict(score=score, fold=base["fold"], y=y, inner=inner), chosen
def knapsack(opts, budget):
    """opts: per dataset list of (cost, handoffs, alpha). Pick one per dataset, total cost <= budget, minimal handoffs (DP on cost/0.25)."""
    q = lambda c: int(round(c / 0.25)); B = q(budget); best = {0: (0, [])}
    for o in opts:
        nb = {}
        for c, (h, pick) in best.items():
            for cost, ho, al in o:
                cc = c + q(cost)
                if cc > B: continue
                if cc not in nb or nb[cc][0] > h + ho: nb[cc] = (h + ho, pick + [al])
        best = nb
    return min(best.values(), key=lambda t: t[0])[1]
def run_r3(name, desc, extra):
    Ds = {}; chosen = {}; dec = {}
    for ds in DS:
        D, chosen[ds] = best_by_inner_auc(ds, pool_names(ds, extra)); Ds[ds] = D; d_ = np.zeros(len(D["y"]), int)
        for i in range(5):
            a, si = D["inner"][i]; yi = D["y"][a].astype(bool); tf = precision_fail(si, yi, 0.95); tp = min(crc_pass(si[yi], 0.008), tf)
            b = D["fold"] == i; s = D["score"][b]; x = np.zeros(b.sum(), int); x[s <= tp] = 1; x[s > tf] = -1; d_[b] = x
        dec[ds] = d_
    per = {ds: tally(dec[ds], Ds[ds]["y"]) for ds in DS}
    P = tally(np.concatenate([dec[ds] for ds in DS]), np.concatenate([Ds[ds]["y"] for ds in DS]))
    return dict(round=name, desc=desc, pooled=P, per_dataset=per, models_per_fold=chosen)
def run_r12(name, desc, extra):
    """DROID: rank-average ensemble of the proprio bag5 and the camera bag (same folds; percentiles against each fold's inner scores);
    other datasets: the R11 per-fold choice by inner AUC. Thresholds as R3 (per-dataset CRC alpha 0.8%, precision-95 fail)."""
    from precision_push import rank_avg
    Ds = {}; chosen = {}; dec = {}
    for ds in DS:
        if ds.startswith("droid"): D = rank_avg([load(ds, "bag5"), load(ds, "cam_bag")]); chosen[ds] = "rank-avg(bag5, cam_bag)"
        else: D, chosen[ds] = best_by_inner_auc(ds, pool_names(ds, extra))
        Ds[ds] = D; d_ = np.zeros(len(D["y"]), int)
        for i in range(5):
            a, si = D["inner"][i]; yi = D["y"][a].astype(bool); tf = precision_fail(si, yi, 0.95); tp = min(crc_pass(si[yi], 0.008), tf)
            b = D["fold"] == i; sc = D["score"][b]; x = np.zeros(b.sum(), int); x[sc <= tp] = 1; x[sc > tf] = -1; d_[b] = x
        dec[ds] = d_
    per = {ds: tally(dec[ds], Ds[ds]["y"]) for ds in DS}
    P = tally(np.concatenate([dec[ds] for ds in DS]), np.concatenate([Ds[ds]["y"] for ds in DS]))
    return dict(round=name, desc=desc, pooled=P, per_dataset=per, models_per_fold=chosen)
def run_top2(name, desc, extra):
    """per fold: rank-average of the two configs with the highest inner AUC (choice inside training folds); R3 thresholds"""
    Ds = {}; chosen = {}; dec = {}
    for ds in DS:
        names = pool_names(ds, extra); Z = {n: load(ds, n) for n in names}; y = Z[names[0]]["y"]; fold = Z[names[0]]["fold"]
        score = np.zeros(len(y)); inner = {}; ch = {}
        for i in range(5):
            a = Z[names[0]][f"in{i}_rows"]; top = sorted(names, key=lambda n: -(core.auc(y[a], Z[n][f"in{i}_score"]) or 0))[:2]; ch[i] = top
            refs = [np.sort(Z[n][f"in{i}_score"]) for n in top]; b = fold == i
            score[b] = np.mean([np.searchsorted(r, Z[n]["score"][b], side="right") / len(r) for r, n in zip(refs, top)], 0)
            inner[i] = (a, np.mean([np.searchsorted(r, Z[n][f"in{i}_score"], side="right") / len(r) for r, n in zip(refs, top)], 0))
        D = dict(score=score, fold=fold, y=y, inner=inner); Ds[ds] = D; chosen[ds] = ch; d_ = np.zeros(len(y), int)
        for i in range(5):
            a, si = inner[i]; yi = y[a].astype(bool); tf = precision_fail(si, yi, 0.95); tp = min(crc_pass(si[yi], 0.008), tf)
            b = fold == i; sc = score[b]; x = np.zeros(b.sum(), int); x[sc <= tp] = 1; x[sc > tf] = -1; d_[b] = x
        dec[ds] = d_
    per = {ds: tally(dec[ds], Ds[ds]["y"]) for ds in DS}
    P = tally(np.concatenate([dec[ds] for ds in DS]), np.concatenate([Ds[ds]["y"] for ds in DS]))
    return dict(round=name, desc=desc, pooled=P, per_dataset=per, models_per_fold=chosen)
def run(name, desc, extra):
    Ds = {}; chosen = {}
    for ds in DS: Ds[ds], chosen[ds] = best_by_inner_auc(ds, pool_names(ds, extra))
    dec = {ds: np.zeros(len(D["y"]), int) for ds, D in Ds.items()}; alphas = {}
    for i in range(5):
        opts, thr = [], {}
        for ds, D in Ds.items():
            a, si = D["inner"][i]; yi = D["y"][a].astype(bool); tf = precision_fail(si, yi, 0.95); F = int(yi.sum()); o = []
            for al in GRID:
                tp = min(crc_pass(si[yi], al), tf); o.append((al * F, int(((si > tp) & (si <= tf)).sum()), al)); thr[(ds, al)] = (tp, tf)
            opts.append(o)
        tot_f = sum(int(D["y"][D["inner"][i][0]].sum()) for D in Ds.values()); pick = knapsack(opts, TARGET_LT * tot_f * 0.97)   # 0.8% with a small margin
        for (ds, D), al in zip(Ds.items(), pick):
            tp, tf = thr[(ds, al)]; b = D["fold"] == i; s = D["score"][b]; d_ = np.zeros(b.sum(), int); d_[s <= tp] = 1; d_[s > tf] = -1; dec[ds][b] = d_
            alphas.setdefault(ds, []).append(al)
    per = {ds: tally(dec[ds], Ds[ds]["y"]) for ds in DS}
    P = tally(np.concatenate([dec[ds] for ds in DS]), np.concatenate([Ds[ds]["y"] for ds in DS]))
    return dict(round=name, desc=desc, pooled=P, per_dataset=per, alphas_per_fold=alphas, models_per_fold=chosen)
if __name__ == "__main__":
    prev = json.load(open(f"{OUT}/rounds.json")); best_rate = min(r["to_person_rate"] for r in prev["rounds"] if r["meets_let_through"])
    p2 = f"{OUT}/rounds2.json"; R2 = json.load(open(p2))["rounds"] if os.path.exists(p2) else []
    plan = [("R9", "R3 rule (one conformal let-through rate per dataset, alpha 0.8%; precision-95 fail) with REASSEMBLE temporal context and DROID camera streams added to the model pool", ["prev_gbm", "prev_rich_bag", "cam_lr", "cam_bag"]),
            ("R8", "R3 models + per-dataset let-through budgets (knapsack in training folds) + precision-95 fail", []),
            ("R10", "R9 ablation: temporal context only (no cameras)", ["prev_gbm", "prev_rich_bag"]),
            ("R11", "R9 ablation: cameras only (no temporal context)", ["cam_lr", "cam_bag"]),
            ("R12", "R11 + DROID rank-average ensemble of the proprioception bag and the camera bag", ["cam_lr", "cam_bag"]),
            ("R13", "R11 + a larger camera head (64 image PCs, 5-GBM bag) in the DROID model pool", ["cam_lr", "cam_bag", "cam64_bag"]),
            ("R14", "R13 pool; per fold a rank-average of the two configs with the highest inner AUC", ["cam_lr", "cam_bag", "cam64_bag"]),
            ("R15", "R13 pool + camera head with 64 PCs and a deeper single GBM", ["cam_lr", "cam_bag", "cam64_bag", "cam64_deep"]),
            ("R16", "R15 pool; per fold a rank-average of the two configs with the highest inner AUC", ["cam_lr", "cam_bag", "cam64_bag", "cam64_deep"]),
            ("R17", "R15 pool + camera head with 128 PCs and a deeper single GBM", ["cam_lr", "cam_bag", "cam64_bag", "cam64_deep", "cam128_deep"]),
            ("R18", "R17 pool; per fold a rank-average of the two configs with the highest inner AUC", ["cam_lr", "cam_bag", "cam64_bag", "cam64_deep", "cam128_deep"]),
            ("R19", "R17 pool + camera head with 128 PCs and a 5-GBM bag", ["cam_lr", "cam_bag", "cam64_bag", "cam64_deep", "cam128_deep", "cam128_bag"]),
            ("R20", "R19 pool; per fold a rank-average of the two configs with the highest inner AUC", ["cam_lr", "cam_bag", "cam64_bag", "cam64_deep", "cam128_deep", "cam128_bag"]),
            ("R21", "R19 pool + camera head with 128 PCs and logistic regression", ["cam_lr", "cam_bag", "cam64_bag", "cam64_deep", "cam128_deep", "cam128_bag", "cam128_lr"])]
    which = sys.argv[1:] or [p[0] for p in plan]
    for name, desc, extra in plan:
        if name not in which or any(r["round"] == name for r in R2): continue
        r = (run if name == "R8" else run_r12 if name == "R12" else run_top2 if name in ("R14", "R16", "R18", "R20") else run_r3)(name, desc, extra); P = r["pooled"]; r["meets_let_through"] = P["let_through"][0] / P["let_through"][1] <= TARGET_LT
        r["to_person_rate"] = round(P["to_person"][0] / P["to_person"][1], 4)
        prior = [x["to_person_rate"] for x in R2 if x["meets_let_through"]] + [best_rate]
        r["gain"] = bool(r["meets_let_through"] and r["to_person_rate"] < min(prior) - 1e-9)
        R2.append(r); json.dump(dict(rounds=R2), open(p2, "w"), indent=1, default=float)
        print(name, "LT", P["let_through"][:2], "person", P["to_person"][:2], r["to_person_rate"], "goodC", P["good_committed"][:2], "rej", P["rejected"][0], "prec", P["reject_precision"][:2], "meets", r["meets_let_through"], "gain", r["gain"], flush=True)
