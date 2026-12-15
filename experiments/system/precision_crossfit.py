# precision_crossfit.py scores|rules — remove the inner/outer scale drift (precision push R24-R25, 2026-12-11 night). Non-sealed data only.
# Nested grouped CV as before, but each outer test fold is scored by the AVERAGE of the five inner-fold models whose out-of-fold scores set
# the thresholds ("cross-fit"), so thresholds and test scores share one scale. One config per dataset (the one R19 picked most often).
#   R24  per-dataset conformal commit (alpha 0.8%) + precision-95 reject, on cross-fit scores.
#   R25  per-dataset let-through budgets (knapsack in the training folds, as R8) on cross-fit scores.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data
from precision_push import DS, crc_pass, precision_fail, tally, cam_block, prev_block, CamHead
from precision_rounds2 import knapsack, GRID
from sklearn.model_selection import GroupKFold
CK = "runs/system/precision_crossfit"; os.makedirs(CK, exist_ok=True); OUT = "experiments/system/reports/precision_push"
PICK = {"hsr": (["quarters"], "gbm"), "reassemble": (["stat", "rich", "post", "chronos"], "gbm"), "droid:CLVR": (["x", "CAM"], "cam64_gbm_deep"),
        "droid:RAIL": (["x", "CAM"], "cam_bag5"), "droid:RPL": (["x"], "logreg"), "droid:TRI": (["x", "CAM"], "cam_bag5"),
        "droid:IRIS": (["x"], "logreg"), "droid:PennPAL": (["x", "CAM"], "cam64_gbm_deep")}
def scores():
    for ds in DS:
        p = f"{CK}/{ds.replace(':', '_')}.npz"
        if os.path.exists(p): continue
        t0 = time.time(); d = data.load(ds); y = d["y"].astype(int); g = d["group"]; feats, model = PICK[ds]
        X = np.nan_to_num(np.hstack([cam_block(ds, d) if f == "CAM" else d["blocks"][f] for f in feats]).astype(np.float32))
        s = np.zeros(len(y)); fold = np.zeros(len(y), int); inner = {}
        for i, (a, b) in enumerate(GroupKFold(5).split(X, y, g)):
            si = np.zeros(len(a)); preds = []
            for aa, bb in GroupKFold(5).split(X[a], y[a], g[a]):
                m = core.model(model).fit(X[a][aa], y[a][aa]); si[bb] = m.score(X[a][bb]); preds.append(m.score(X[b]))
            s[b] = np.mean(preds, 0); fold[b] = i; inner[i] = (a, si)
        np.savez_compressed(p, score=s, fold=fold, y=y, **{f"in{i}_rows": inner[i][0] for i in inner}, **{f"in{i}_score": inner[i][1] for i in inner})
        print("crossfit", ds, feats, model, "AUC", core.auc(y, s), f"{time.time() - t0:.0f}s", flush=True)
def loadD(ds):
    z = np.load(f"{CK}/{ds.replace(':', '_')}.npz"); return dict(score=z["score"], fold=z["fold"], y=z["y"], inner={i: (z[f"in{i}_rows"], z[f"in{i}_score"]) for i in range(5)})
def knap_round(Ds, grid, margin=0.97):
    DSL = list(Ds)
    dec = {ds: np.zeros(len(D["y"]), int) for ds, D in Ds.items()}; alphas = {}
    for i in range(5):
        opts, thr = [], {}
        for ds, D in Ds.items():
            a, si = D["inner"][i]; yi = D["y"][a].astype(bool); tf = precision_fail(si, yi, 0.95); F = int(yi.sum()); o = []
            for al in grid:
                tp = min(crc_pass(si[yi], al), tf); o.append((al * F, int(((si > tp) & (si <= tf)).sum()), al)); thr[(ds, al)] = (tp, tf)
            opts.append(o)
        tot = sum(int(D["y"][D["inner"][i][0]].sum()) for D in Ds.values()); pick = knapsack(opts, 0.008 * tot * margin)
        for (ds, D), al in zip(Ds.items(), pick):
            tp, tf = thr[(ds, al)]; b = D["fold"] == i; sc = D["score"][b]; z = np.zeros(b.sum(), int); z[sc <= tp] = 1; z[sc > tf] = -1; dec[ds][b] = z; alphas.setdefault(ds, []).append(al)
    knap_round.last_dec = dec
    return dict(per_dataset={ds: tally(dec[ds], Ds[ds]["y"]) for ds in DSL}, pooled=tally(np.concatenate([dec[ds] for ds in DSL]), np.concatenate([Ds[ds]["y"] for ds in DSL])), alphas=alphas)
def rules_noiris():
    Ds = {ds: loadD(ds) for ds in DS if ds != "droid:IRIS"}; out = json.load(open(f"{OUT}/crossfit_R24_R25.json"))
    FINE = [0.0, 0.002, 0.004, 0.006, 0.008, 0.01, 0.012, 0.016, 0.02, 0.024, 0.032, 0.04, 0.048, 0.064, 0.08, 0.1]
    out["R27"] = knap_round(Ds, FINE); out["R27"]["note"] = "R26 rule, IRIS excluded (pooled 0.8% only; cells may exceed)"
    np.savez_compressed(f"{CK}/R27_decisions.npz", **{ds.replace(":", "_"): knap_round.last_dec[ds] for ds in Ds})
    out["R28"] = knap_round(Ds, [a for a in FINE if a <= 0.008]); out["R28"]["note"] = "knapsack, IRIS excluded, every cell capped at alpha 0.8% (per-cell target)"
    json.dump(out, open(f"{OUT}/crossfit_R24_R25.json", "w"), indent=1, default=float)
    for k in ("R27", "R28"):
        P = out[k]["pooled"]; print(k, "LT", P["let_through"][:2], "person", P["to_person"][:2], "goodC", P["good_committed"][:2], "rej", P["rejected"][0], "prec", P["reject_precision"][:2], flush=True)
        for ds, t in out[k]["per_dataset"].items(): print("   ", ds, "LT", t["let_through"][:2], "person", t["to_person"][:2], "goodC", t["good_committed"][:2])
def rules_capsweep():
    Ds = {ds: loadD(ds) for ds in DS if ds != "droid:IRIS"}; out = json.load(open(f"{OUT}/crossfit_R24_R25.json"))
    FINE = [0.0, 0.002, 0.004, 0.006, 0.008, 0.01, 0.012, 0.016, 0.02, 0.024, 0.032, 0.04, 0.048, 0.064, 0.08, 0.1]; out["R29"] = {}
    for cap in (0.008, 0.012, 0.016, 0.024):
        r = knap_round(Ds, [a for a in FINE if a <= cap]); worst = max((t["let_through"][0] / max(t["let_through"][1], 1), ds) for ds, t in r["per_dataset"].items())
        r["worst_cell_let_through"] = [round(worst[0], 4), worst[1]]; out["R29"][f"cap {cap}"] = r; P = r["pooled"]
        print("R29 cap", cap, "LT", P["let_through"][:2], "person", P["to_person"][:2], "goodC", P["good_committed"][:2], "worst cell", r["worst_cell_let_through"], flush=True)
    json.dump(out, open(f"{OUT}/crossfit_R24_R25.json", "w"), indent=1, default=float)
def rules_more():
    Ds = {ds: loadD(ds) for ds in DS}; out = json.load(open(f"{OUT}/crossfit_R24_R25.json"))
    out["R26"] = knap_round(Ds, [0.0, 0.002, 0.004, 0.006, 0.008, 0.01, 0.012, 0.016, 0.02, 0.024, 0.032, 0.04, 0.048, 0.064, 0.08, 0.1])
    json.dump(out, open(f"{OUT}/crossfit_R24_R25.json", "w"), indent=1, default=float)
    P = out["R26"]["pooled"]; print("R26", "LT", P["let_through"][:2], "person", P["to_person"][:2], "goodC", P["good_committed"][:2], "rej", P["rejected"][0], "prec", P["reject_precision"][:2], "alphas", out["R26"]["alphas"], flush=True)
def rules():
    Ds = {ds: loadD(ds) for ds in DS}; out = {}
    # R24: per-dataset alpha 0.8%
    dec = {}
    for ds, D in Ds.items():
        y = D["y"].astype(bool); x = np.zeros(len(y), int)
        for i in range(5):
            a, si = D["inner"][i]; yi = y[a]; tf = precision_fail(si, yi, 0.95); tp = min(crc_pass(si[yi], 0.008), tf); b = D["fold"] == i
            x[b & (D["score"] <= tp)] = 1; x[b & (D["score"] > tf)] = -1
        dec[ds] = x
    out["R24"] = dict(per_dataset={ds: tally(dec[ds], Ds[ds]["y"]) for ds in DS}, pooled=tally(np.concatenate([dec[ds] for ds in DS]), np.concatenate([Ds[ds]["y"] for ds in DS])))
    # R25: knapsack budgets
    dec = {ds: np.zeros(len(D["y"]), int) for ds, D in Ds.items()}; alphas = {}
    for i in range(5):
        opts, thr = [], {}
        for ds, D in Ds.items():
            a, si = D["inner"][i]; yi = D["y"][a].astype(bool); tf = precision_fail(si, yi, 0.95); F = int(yi.sum()); o = []
            for al in GRID:
                tp = min(crc_pass(si[yi], al), tf); o.append((al * F, int(((si > tp) & (si <= tf)).sum()), al)); thr[(ds, al)] = (tp, tf)
            opts.append(o)
        tot = sum(int(D["y"][D["inner"][i][0]].sum()) for D in Ds.values()); pick = knapsack(opts, 0.008 * tot * 0.97)
        for (ds, D), al in zip(Ds.items(), pick):
            tp, tf = thr[(ds, al)]; b = D["fold"] == i; sc = D["score"][b]; z = np.zeros(b.sum(), int); z[sc <= tp] = 1; z[sc > tf] = -1; dec[ds][b] = z; alphas.setdefault(ds, []).append(al)
    out["R25"] = dict(per_dataset={ds: tally(dec[ds], Ds[ds]["y"]) for ds in DS}, pooled=tally(np.concatenate([dec[ds] for ds in DS]), np.concatenate([Ds[ds]["y"] for ds in DS])), alphas=alphas)
    json.dump(out, open(f"{OUT}/crossfit_R24_R25.json", "w"), indent=1, default=float)
    for k, v in out.items():
        P = v["pooled"]; print(k, "LT", P["let_through"][:2], "person", P["to_person"][:2], "goodC", P["good_committed"][:2], "rej", P["rejected"][0], "prec", P["reject_precision"][:2], flush=True)
if __name__ == "__main__":
    if sys.argv[1] == "scores": os.nice(10); scores(); print("CROSSFIT SCORES DONE", flush=True)
    elif sys.argv[1] == "more": rules_more()
    elif sys.argv[1] == "noiris": rules_noiris()
    elif sys.argv[1] == "capsweep": rules_capsweep()
    else: rules()
