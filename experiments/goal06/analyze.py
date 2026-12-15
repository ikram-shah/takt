# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# analyze.py <round> — misses and false alarms by action / robot / failure type / signal (dev only)
import sys, json
_a = sys.argv; sys.argv = ["loop.py", "r0"]
src = open("experiments/goal06/loop.py").read().split("# ---------------- run ----------------")[0]
exec(src); sys.argv = _a
RN = sys.argv[1]; z = np.load(f"{G6}/{RN}_rows.npz"); fR, fH = z["fR5"], z["fH5"]
cR, iR, _ = job_R(fR); miss = iR[~cR]
print("REASSEMBLE failures by verb (caught-before-scrap/total):", {v: f"{int(cR[VERB[iR]==v].sum())}/{int((VERB[iR]==v).sum())}" for v in VERBS})
g = dev[Y[dev] == 0]; print("REASSEMBLE good steps flagged by verb:", {v: f"{int(fR[g][VERB[g]==v].sum())}/{int((VERB[g]==v).sum())}" for v in VERBS})
oc = np.concatenate([Hs[s]["outcome"][Hs[s]["robot"] == "Toyota HSR"] for s in ("train", "val", "test")])
names = {1: "no approach", 2: "no grasp/release", 3: "drop"}
print("Handover HSR failures by task x outcome (caught/total):", {f"{t[:5]}|{names[o]}": f"{int(fH[(HT==t)&(oc==o)].sum())}/{int(((HT==t)&(oc==o)).sum())}" for t in np.unique(HT) for o in (1,2,3)})
print("Handover HSR good flagged by task:", {t[:5]: f"{int(fH[(HT==t)&~HY].sum())}/{int(((HT==t)&~HY).sum())}" for t in np.unique(HT)})
# signal: robust z of a few end-state / extreme signals, missed vs caught failures vs good runs (REASSEMBLE)
of = o_feats(np.arange(len(M))); up, lo = r_feats(np.arange(len(M)), 1.0)
cols = {"end grip": of[:, 0], "end |F|": of[:, 2], "dz start-end": of[:, 5], "post |F|": of[:, 8], "max |F|": up[:, 0], "dur": DUR}
cg = iR[cR]
for k, v in cols.items():
    med, sc = robust(v[g][:, None]); zz = lambda r: float(np.nanmedian(np.abs((v[r] - med[0]) / sc[0])))
    print(f"  |z| median  {k:12s} good {zz(g):5.2f}  caught {zz(cg):5.2f}  missed {zz(miss):5.2f}")
print("missed REASSEMBLE failures by verb:", {v: int((VERB[miss] == v).sum()) for v in VERBS}, "| missed with chain length 1:", int(sum((CHAIN==CHAIN[i]).sum()==1 for i in miss)))
