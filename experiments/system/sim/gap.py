# gap.py — sim-to-real gap check: train on SIMULATION insert cycles, test on REAL REASSEMBLE inserts (validation split only).
# Shared feature space: the 6 wrist F/T channels on the 128-step normalised timeline (trace stats). Reports AUC and catch at the
# 1% point with (a) the cut from sim good cycles and (b) the cut re-set from REASSEMBLE good inserts of the SEARCH split.
# Reference: a model trained on REASSEMBLE search inserts with the same features. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, ".."), os.path.join(HERE, "..", "..", "plateau", "sim")]
import insertion_sim as IS, sensors as S, core, splits

def sim_set(n=8000, seed=4242):
    r = np.random.default_rng(seed); nf = int(0.2 * n); modes = ["success"] * (n - nf) + [["half_seated", "misaligned", "dropped", "jammed", "slip"][i % 5] for i in range(nf)]
    r.shuffle(modes); X = np.stack([IS.cycle(r, m, ["low", "mid", "high"][r.integers(3)])[0] for m in modes])[:, :, :6]
    return S.trace_stats(X), np.array([m != "success" for m in modes])

def main():
    _a = sys.argv; sys.argv = ["g4lib"]; g = {"__name__": "g4"}; exec(open("experiments/goal04/g4lib.py").read(), g); sys.argv = _a
    M, SEQ, Y, VERB, TEST = g["M"], g["SEQ"], g["Y"], g["VERB"], g["TEST"]
    sp = json.load(open(splits.path("reassemble"))); splits.verify("reassemble", sp)
    ins = (VERB == "insert") & ~TEST; grp = M.file.to_numpy()
    va, se = np.where(ins & np.isin(grp, sp["validation"]))[0], np.where(ins & np.isin(grp, sp["search"]))[0]
    Xr = S.trace_stats(SEQ[:, :, :6]); yv, ys = Y[va].astype(bool), Y[se].astype(bool)
    Xs, yy = sim_set(); out = dict(label="SIMULATION -> REAL gap check (train on sim, test on REASSEMBLE validation inserts)", n_val=int(len(va)), n_val_fail=int(yv.sum()))
    ms = core.model("gbm").fit(Xs, yy.astype(int)); sv = ms.score(Xr[va]); s_sim_good = ms.score(Xs[~yy]); s_real_good = ms.score(Xr[se][~ys])
    def ev(s, ref):
        f = s > core.cut_at(ref, core.TS["1%"]); return dict(caught=int(f[yv].sum()), n_fail=int(yv.sum()), flagged=int(f[~yv].sum()), n_good=int((~yv).sum()),
                                                             catch_ci=core.wilson(int(f[yv].sum()), int(yv.sum())), fa_ci=core.wilson(int(f[~yv].sum()), int((~yv).sum())))
    out["sim_trained"] = dict(auc=core.auc(yv, sv), cut_from_sim_goods=ev(sv, s_sim_good), cut_reset_from_real_goods=ev(sv, s_real_good))
    oo, fo = core.oof(Xr[se], ys.astype(int), grp[se], "gbm"); mr = core.model("gbm").fit(Xr[se], ys.astype(int)); rv = mr.score(Xr[va])
    out["real_trained_reference"] = dict(auc=core.auc(yv, rv), cut_from_search_oof_goods=ev(rv, oo[~ys]))
    os.makedirs("experiments/system/reports/sim_gap", exist_ok=True); json.dump(out, open("experiments/system/reports/sim_gap/gap.json", "w"), indent=1)
    print(json.dumps(out, indent=1))

if __name__ == "__main__": main()
