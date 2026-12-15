# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# G3 multi-step catch from its single locked-test run (stored scores); chain cut calibrated on dev inner folds.
import json, numpy as np
exec(open("experiments/goal04/g4lib.py").read())
exec("def chains_eval" + open("experiments/goal04/item12.py").read().split("def chains_eval", 1)[1].split("dev_chain_n =")[0])  # chains_eval, boot_cluster
log = json.load(open(OUT + "/item4.json")); cfg = next(l["cfg"] for l in log if l["round"] == "G3")
z = np.load(OUT + "/locked_scores_G3.npz", allow_pickle=True); S = z["1.0"]; assert (z["ids"] == M.id.to_numpy()[tst]).all()
io = inner_oof(cfg, 1.0, dev); res = {}
for fa in FA_TARGETS:
    cands = np.unique(np.quantile(io[Y[dev] == 0], np.linspace(0.80, 0.9999, 400))); tb = float(io.max())
    for t in cands:
        if chains_eval(io > t, dev)[1].mean() <= fa: tb = float(t); break
    fl = S > tb; c, f, _ = chains_eval(fl, tst); ci = boot_cluster(tst, fl); yt = Y[tst]
    res[str(fa)] = dict(cut=tb, step_catch=float(fl[yt == 1].mean()), step_caught=f"{int(fl[yt==1].sum())}/40", step_fa_n=f"{int(fl[yt==0].sum())}/221",
                        multi_caught=f"{int(c.sum())}/{len(c)}", multi_catch=float(c.mean()), multi_ci=ci[0], chain_fa_n=f"{int(f.sum())}/{len(f)}", chain_fa_ci=ci[1])
    print(fa, {k: v for k, v in res[str(fa)].items() if k in ("step_caught", "step_fa_n", "multi_caught", "chain_fa_n")})
json.dump(res, open(OUT + "/g3_multistep.json", "w"), indent=1, default=lambda v: float(v) if np.isscalar(v) else [float(x) for x in v])
