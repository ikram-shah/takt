# boot_gain.py — paired chain bootstrap of (L+P) - L at the 5% job-FA target, DEV only. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, os, json, numpy as np
sys.argv = [sys.argv[0]]; sys.path.insert(0, os.path.dirname(__file__))
src = open(os.path.join(os.path.dirname(__file__), "full_dev_eval.py")).read().split('out = {"feature"')[0]
src = src.replace("    res = {}\n    for t, f in flags.items():", "    global LAST; LAST = flags\n    res = {}\n    for t, f in flags.items():")
exec(src)
evaluate(["L"]); fL = LAST[0.05].copy(); evaluate(["L", "P"]); fLP = LAST[0.05].copy()
cL, faL = chain_caught(fL); cP, faP = chain_caught(fLP)
chains = np.unique(CHAIN[dev]); fails = {c: [i for i in cL if CHAIN[i] == c] for c in chains}
goodc = [c for c in chains if Y[CHAIN == c].sum() == 0]; gi = {c: k for k, c in enumerate(goodc)}
fl_good_L = {c: bool(fL[CHAIN == c].any()) for c in goodc}; fl_good_P = {c: bool(fLP[CHAIN == c].any()) for c in goodc}
rng = np.random.default_rng(0); d_catch, d_fa = [], []
for _ in range(2000):
    s = rng.choice(chains, len(chains))
    nf = sum(len(fails[c]) for c in s); ng = sum(c in gi for c in s)
    d_catch.append((sum(cP[i] for c in s for i in fails[c]) - sum(cL[i] for c in s for i in fails[c])) / max(nf, 1))
    d_fa.append((sum(fl_good_P[c] for c in s if c in gi) - sum(fl_good_L[c] for c in s if c in gi)) / max(ng, 1))
q = lambda x: [round(float(np.quantile(x, a)), 4) for a in (0.025, 0.5, 0.975)]
out = {"delta_catch_rate (L+P - L) [2.5%, 50%, 97.5%]": q(d_catch), "delta_good_chain_FA [2.5%, 50%, 97.5%]": q(d_fa),
       "L": [int(sum(cL.values())), int(faL.sum())], "L+P": [int(sum(cP.values())), int(faP.sum())]}
print(json.dumps(out)); json.dump(out, open("runs/probes/boot_gain.json", "w"))
