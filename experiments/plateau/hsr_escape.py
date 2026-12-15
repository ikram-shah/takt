# hsr_escape.py — HSR escaped parts per 1,000 trials after Takt's retry + second check, from REAL traces (kept checker D1h, 1% point).
# HSR records no retries, so the second check on a retry cannot be observed: report bounds in counts, no independence assumption.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, numpy as np
_a = sys.argv; sys.argv = ["real_rounds_v2.py", "D1h"]
src = open("experiments/plateau/real_rounds_v2.py").read().split("res = {}")[0]; exec(src); sys.argv = _a
Xh = h_feats(np.arange(len(HY)), ["ft", "joint"]); f = generic(Xh, HY, np.arange(len(HY)), types=HT)
oc = np.concatenate([Hs[s]["outcome"][Hs[s]["robot"] == "Toyota HSR"] for s in ("train", "val", "test")])
out = {}
for k in ("1%", "5%"):
    fl = f[k]; n = len(HY); miss = int((HY & ~fl).sum()); caught = int((HY & fl).sum()); fs = int((~HY & fl).sum())
    out[k] = dict(trials=n, failures=int(HY.sum()), first_check_missed=miss, flagged_failures=caught, false_stops=fs, good=int((~HY).sum()),
                  escapes_per_1000_lower=1000 * miss / n, escapes_per_1000_upper=1000 * (miss + caught) / n, no_checker_per_1000=1000 * HY.sum() / n,
                  missed_by_outcome={str(o): int((HY & ~fl & (oc == o)).sum()) for o in (1, 2, 3)})
    print("HSR", k, out[k], flush=True)
json.dump(out, open(ROOT + "/plateau_v2/hsr_escape.json", "w"), indent=1)
