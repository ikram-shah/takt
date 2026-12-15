# cross_check_all.py — extended cross-check (protocol locked in DECISIONS.md 2026-12-07): REASSEMBLE non-exam + HSR (as before)
# + every non-exam DROID lab (all failures). Same 5-fold-within-cell rule. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, glob
src = open("experiments/overnight/cross_check.py").read()
exec(src.split("for p in sorted(glob.glob(CELLS + \"/*.npz\")):")[0])          # REASSEMBLE + HSR exactly as before -> out, raw
for p in sorted(glob.glob(ROOT + "/cells_all/*.npz")):
    z = np.load(p); lab = os.path.basename(p)[:-4]; y = ~z["success"].astype(bool)
    if len(np.unique(z["scene"])) < 5: print(lab, "skipped: < 5 scenes"); continue
    fD, _ = generic(lab, np.nan_to_num(z["X"]), y, z["scene"])
    out[f"DROID {lab}"], raw[lab] = summ(f"DROID {lab}", y, fD, z["scene"])
    out[f"DROID {lab}"]["scenes"] = int(len(np.unique(z["scene"])))
exec("r = np.random.default_rng(1)" + src.split("r = np.random.default_rng(1)", 1)[1].replace('CELLS + "/cross_check.json"', 'CELLS + "/cross_check_all.json"'))
d = {k: v for k, v in out.items() if k.startswith("DROID")}
print("DROID only:", sum(v["caught"] for v in d.values()), "/", sum(v["failures"] for v in d.values()), "FA", sum(v["false_alarms"] for v in d.values()), "/", sum(v["successes"] for v in d.values()))
rr = np.random.default_rng(2); bc, bf = [], []
cells_d = [raw[k] for k in raw if k not in ("R", "H")]
for _ in range(1000):
    c = f = nf = ns = 0
    for y, fl, g in cells_d:
        ug = np.unique(g); by = {k: np.where(g == k)[0] for k in ug}; idx = np.concatenate([by[k] for k in rr.choice(ug, len(ug))])
        c += fl[idx][y[idx]].sum(); nf += y[idx].sum(); f += fl[idx][~y[idx]].sum(); ns += (~y[idx]).sum()
    bc.append(c / nf); bf.append(f / ns)
F = sum(v["failures"] for v in d.values()); C = sum(v["caught"] for v in d.values()); S = sum(v["successes"] for v in d.values()); FA = sum(v["false_alarms"] for v in d.values())
out["DROID_POOLED"] = dict(failures=F, caught=C, through=F - C, successes=S, false_alarms=FA, catch=C / F, catch_ci=[float(np.quantile(bc, .025)), float(np.quantile(bc, .975))],
                          fa=FA / S, fa_ci=[float(np.quantile(bf, .025)), float(np.quantile(bf, .975))])
print("DROID_POOLED", json.dumps(out["DROID_POOLED"], default=float))
json.dump(out, open(CELLS + "/cross_check_all.json", "w"), indent=1, default=float)
