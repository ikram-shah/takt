# precision_vlm_round.py — round R23: VLM second opinion on the unsure band, combined with the checker (non-sealed, nested grouped CV).
# Stage 1 = R19 per-fold choice; commit at alpha1, reject at precision-95 (training folds). In the training-fold band, a logistic combiner
# of [checker score, VLM P(yes) ext1, VLM P(yes) wrist] is fitted (rows with VLM answers only); its band thresholds come from its own
# out-of-fold scores within the training band (CRC commit with alpha2 = budget share, precision-95 reject). Outer test band rows with VLM
# answers get the stage-2 decision; the rest stay with a person. Non-DROID cells keep R19. Budget split: alpha1 + share for stage 2 such that
# expected total let-through <= 0.8% of training failures. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data
from precision_push import DS, crc_pass, precision_fail, tally
from precision_rounds2 import best_by_inner_auc, pool_names
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
P = ["cam_lr", "cam_bag", "cam64_bag", "cam64_deep", "cam128_deep", "cam128_bag"]; OUT = "experiments/system/reports/precision_push"
def vlm_feats(ds, rid):
    p = f"runs/system/cache/droidvlm_{ds.split(':')[1]}.npz"
    h = np.load(p, allow_pickle=True)["d"].item() if os.path.exists(p) else {}
    return np.array([h.get(str(r), [np.nan, np.nan]) for r in rid], float)
def run(alpha1):
    per, parts = {}, []
    for ds in DS:
        D, _ = best_by_inner_auc(ds, pool_names(ds, P)); y = D["y"].astype(bool); dec = np.zeros(len(y), int); s = D["score"]
        d = data.load(ds); g = d["group"]; V = vlm_feats(ds, d["rowid"].astype(str)) if ds.startswith("droid") else None
        for i in range(5):
            a, si = D["inner"][i]; yi = y[a]; b = np.where(D["fold"] == i)[0]
            if V is None:                                                  # non-DROID: R19 as is
                tf = precision_fail(si, yi, 0.95); tp = min(crc_pass(si[yi], 0.008), tf); dec[b[s[b] <= tp]] = 1; dec[b[s[b] > tf]] = -1; continue
            tf = precision_fail(si, yi, 0.95); tp = min(crc_pass(si[yi], alpha1), tf); dec[b[s[b] <= tp]] = 1; dec[b[s[b] > tf]] = -1
            inb = (si > tp) & (si <= tf); bt = a[inb]; bt = bt[~np.isnan(V[bt]).any(1)]
            be = b[(s[b] > tp) & (s[b] <= tf)]; be = be[~np.isnan(V[be]).any(1)]
            if len(bt) < 40 or y[bt].sum() < 8 or (~y[bt]).sum() < 8 or len(np.unique(g[bt])) < 5 or not len(be): continue
            sc_in = dict(zip(a, si)); Xb = np.column_stack([[sc_in[r] for r in bt], V[bt]]); yb = y[bt]
            s2 = np.zeros(len(bt))
            for aa, bb in GroupKFold(min(5, len(np.unique(g[bt])))).split(Xb, yb, g[bt]):
                s2[bb] = LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000).fit(Xb[aa], yb[aa]).predict_proba(Xb[bb])[:, 1]
            a2 = min(1.0, (0.008 - alpha1) * int(yi.sum()) / max(int(yb.sum()), 1))
            tf2 = precision_fail(s2, yb, 0.95); tp2 = min(crc_pass(s2[yb], a2), tf2)
            m = LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000).fit(Xb, yb)
            st = m.predict_proba(np.column_stack([s[be], V[be]]))[:, 1]; dec[be[st <= tp2]] = 1; dec[be[st > tf2]] = -1
        per[ds] = tally(dec, y); parts.append((dec, y))
    return per, tally(np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts]))
if __name__ == "__main__":
    out = {}
    for a1 in (0.004, 0.006):
        per, Pp = run(a1); out[f"alpha1={a1}"] = dict(per_dataset=per, pooled=Pp)
        print("R23 alpha1", a1, "LT", Pp["let_through"][:2], "person", Pp["to_person"][:2], "goodC", Pp["good_committed"][:2], "rej", Pp["rejected"][0], "prec", Pp["reject_precision"][:2], flush=True)
    json.dump(out, open(f"{OUT}/vlm_R23.json", "w"), indent=1, default=float)
