# precision_extras.py — round-3 side analyses on NON-SEALED data (2026-12-11 night). Stored nested-CV scores + cached features only.
#  A. Catch at a fixed false-alarm rate per cell (1% and 5%), from the R19 per-fold model choice: cut from training-fold good scores,
#     applied to the outer test fold, pooled over folds -> recall n/N and false alarms n/N with Wilson 95%. All non-sealed rows (larger N).
#  B. DROID label-noise ceiling: DROID labels are the operator's episode success flag (one step = one episode). (i) folder vs flag
#     disagreements; (ii) confident-learning estimate of mislabels from out-of-fold scores (Northcutt et al. 2021 per-class thresholds),
#     an UPPER bound on noise, not a measurement; (iii) R19 decisions on the "clean" subset (confident-learning flags removed), labelled as
#     a ceiling (removing flagged rows also removes hard rows, so it is optimistic).
#  C. Learning curve per cell: train on N labelled runs (groups) of that cell only, choose thresholds inside the training runs
#     (inner OOF, CRC alpha 0.8%, precision-95 fail), test on the rest of the cell; 3 seeds; report to-person / let-through counts.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data
from precision_push import DS, crc_pass, precision_fail, tally, cam_block
from precision_rounds2 import best_by_inner_auc, pool_names
OUT = "experiments/system/reports/precision_push"; R19POOL = ["cam_lr", "cam_bag", "cam64_bag", "cam64_deep", "cam128_deep", "cam128_bag"]
res = {"A_fixed_fa": {}, "B_label_noise": {}, "C_learning_curve": {}}
D19 = {ds: best_by_inner_auc(ds, pool_names(ds, R19POOL))[0] for ds in DS}
for ds, D in D19.items():
    y = D["y"].astype(bool); out = {}
    for k, t in (("1%", 0.009), ("5%", 0.05)):
        f = np.zeros(len(y), bool)
        for i in range(5):
            a, si = D["inner"][i]; b = D["fold"] == i; f[b] = D["score"][b] > core.cut_at(si[~y[a]], t)
        out[k] = dict(recall=[int((f & y).sum()), int(y.sum()), core.wilson(int((f & y).sum()), int(y.sum()))], false_alarms=[int((f & ~y).sum()), int((~y).sum()), core.wilson(int((f & ~y).sum()), int((~y).sum()))])
    res["A_fixed_fa"][ds] = out
for ds in [d for d in DS if d.startswith("droid")]:
    D = D19[ds]; y = D["y"].astype(bool); s = D["score"]; d = data.load(ds); rid = d["rowid"].astype(str)
    disagree = int(sum(("/failure/" in r) != bool(v) for r, v in zip(rid, y)))
    t_f, t_s = s[y].mean(), (1 - s[~y]).mean()                             # per-class average self-confidence (confident learning)
    sus_fail = (~y) & (s >= t_f); sus_succ = y & ((1 - s) >= t_s)          # labelled success but looks like failure / vice versa
    clean = ~(sus_fail | sus_succ)
    res["B_label_noise"][ds] = dict(rows=int(len(y)), folder_flag_disagreements=disagree, confident_learning_flags=[int(sus_fail.sum() + sus_succ.sum()), int(len(y)), core.wilson(int(sus_fail.sum() + sus_succ.sum()), int(len(y)))],
                                    flagged_success_labelled=int(sus_fail.sum()), flagged_failure_labelled=int(sus_succ.sum()), clean_rows=int(clean.sum()))
# R19 decisions recomputed on all rows, then tallied on the clean subset (ceiling) for DROID
def decide(D):
    y = D["y"].astype(bool); dec = np.zeros(len(y), int)
    for i in range(5):
        a, si = D["inner"][i]; yi = y[a]; tf = precision_fail(si, yi, 0.95); tp = min(crc_pass(si[yi], 0.008), tf); b = D["fold"] == i
        dec[b & (D["score"] <= tp)] = 1; dec[b & (D["score"] > tf)] = -1
    return dec
for ds in res["B_label_noise"]:
    D = D19[ds]; y = D["y"].astype(bool); s = D["score"]; t_f, t_s = s[y].mean(), (1 - s[~y]).mean(); clean = ~(((~y) & (s >= t_f)) | (y & ((1 - s) >= t_s)))
    dec = decide(D); res["B_label_noise"][ds]["R19_all"] = tally(dec, y); res["B_label_noise"][ds]["R19_clean_subset_CEILING"] = tally(dec[clean], y[clean])
# C: learning curve
REC = {"hsr": (["ftj"], "logreg"), "reassemble": (["stat", "post"], "gbm")}
for ds in DS:
    d = data.load(ds); y = d["y"].astype(int); g = d["group"]; ug = np.unique(g)
    X = np.nan_to_num((np.hstack([d["blocks"][b] for b in REC[ds][0]]) if ds in REC else np.hstack([d["blocks"]["x"], cam_block(ds, d)])).astype(np.float32))
    model = REC[ds][1] if ds in REC else "cam_logreg"; curve = []
    for N in [n for n in (20, 40, 80, 160, 320, 640, 1280, 2560) if n < 0.8 * len(ug)] + [int(0.8 * len(ug))]:
        reps = []
        for seed in range(3):
            r = np.random.default_rng(seed); tr_g = r.choice(ug, N, replace=False); tr = np.isin(g, tr_g); te = ~tr
            if y[tr].sum() < 10 or (y[tr] == 0).sum() < 10 or len(np.unique(g[tr])) < 5: continue
            si, _ = core.oof(X[tr], y[tr], g[tr], model); yi = y[tr].astype(bool); tf = precision_fail(si, yi, 0.95); tp = min(crc_pass(si[yi], 0.008), tf)
            st = core.model(model).fit(X[tr], y[tr]).score(X[te]); dec = np.where(st <= tp, 1, np.where(st > tf, -1, 0)); t = tally(dec, y[te])
            reps.append((t["to_person"][0], t["to_person"][1], t["let_through"][0], t["let_through"][1], int(tr.sum())))
        if reps:
            tp_ = sum(x[0] for x in reps); n_ = sum(x[1] for x in reps); lt = sum(x[2] for x in reps); nf = sum(x[3] for x in reps)
            curve.append(dict(train_groups=N, train_rows_mean=int(np.mean([x[4] for x in reps])), seeds=len(reps), to_person=[tp_, n_, core.wilson(tp_, n_)], let_through=[lt, nf, core.wilson(lt, nf)]))
    res["C_learning_curve"][ds] = curve; print("curve", ds, [(c["train_groups"], round(c["to_person"][0] / c["to_person"][1], 3), c["let_through"][0]) for c in curve], flush=True)
json.dump(res, open(f"{OUT}/extras_round3.json", "w"), indent=1, default=float); print("EXTRAS DONE", flush=True)
