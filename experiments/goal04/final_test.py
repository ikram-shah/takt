# final_test.py <name> — run ONE kept item-4 candidate on the locked REASSEMBLE test, exactly once (marker file guard).
# Model trained on the whole dev pool; cuts from dev inner folds at 1/3/5/10% false alarms; checkpoints 25/50/75/100%.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import json, sys, numpy as np
exec(open("experiments/goal04/g4lib.py").read())
name = sys.argv[1]
log = json.load(open(OUT + "/item4.json")); cfg = next(l["cfg"] for l in log if l["round"] == name and l["kept"])
marker = OUT + f"/LOCKED_RUN_{name}.done"; assert not os.path.exists(marker), "this candidate already ran on the locked test"
open(marker, "w").write(time.ctime())
FRACS = (0.25, 0.5, 0.75, 1.0); S, thr = {}, {}
for f in FRACS:
    io = inner_oof(cfg, f, dev); thr[f] = {fa: thr_at(io[Y[dev] == 0], fa) for fa in FA_TARGETS}
    S[f] = fit_pred(cfg, f, dev, tst)
yt = Y[tst]; res = dict(candidate=name, cfg=cfg, auroc={str(f): float(roc_auc_score(yt, S[f])) for f in FRACS}, curve={})
for f in FRACS:
    res["curve"][str(f)] = {}
    for fa in FA_TARGETS:
        fl = S[f] > thr[f][fa]; c, s = fl[yt == 1], fl[yt == 0]
        res["curve"][str(f)][str(fa)] = dict(cut=thr[f][fa], catch=float(c.mean()), catch_ci=boot_rate(c), caught=f"{int(c.sum())}/{len(c)}",
                                             fa=float(s.mean()), fa_ci=boot_rate(s), fa_n=f"{int(s.sum())}/{len(s)}")
pl = VERB[tst] == "place"; res["place"] = {str(fa): f"{int((S[1.0] > thr[1.0][fa])[(yt == 1) & pl].sum())}/{int(((yt == 1) & pl).sum())}" for fa in FA_TARGETS}
np.savez(OUT + f"/locked_scores_{name}.npz", **{str(f): S[f] for f in FRACS}, ids=M.id.to_numpy()[tst])
json.dump(res, open(OUT + f"/locked_{name}.json", "w"), indent=1, default=lambda v: float(v) if np.isscalar(v) else [float(x) for x in v])
for f in (1.0, 0.5): print(f, {fa: (res["curve"][str(f)][str(fa)]["caught"], res["curve"][str(f)][str(fa)]["fa_n"]) for fa in FA_TARGETS})
print("place", res["place"], "auroc", res["auroc"])
