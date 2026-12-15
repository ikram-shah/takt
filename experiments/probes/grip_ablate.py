# grip_ablate.py — which gripper windows carry the signal? (DEV only; same protocol as probe_eval.py)
# grip family = 5 features x 4 windows [whole, first 25%, last 20%, 1 s after]. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, os, json, numpy as np
sys.argv = [sys.argv[0]]; sys.path.insert(0, os.path.dirname(__file__))
exec(open(os.path.join(os.path.dirname(__file__), "probe_eval.py")).read().split("res = {")[0])
G = np.stack([feats[M.id[i]]["grip"] for i in rows])            # (n, 20)
W = {"in-step (whole+first25+last20)": slice(0, 15), "after-step (1 s post)": slice(15, 20), "first 25% only": slice(5, 10)}
out = {}
for k, s in W.items():
    Xg = np.hstack([G[:, s], VOH[rows]]); out[k] = score(Xg, yy); out[k + " +base"] = score(np.hstack([base, Xg]), yy)
for k, v in out.items(): print(f"{k:42s}", v)
json.dump(out, open("runs/probes/grip_ablate.json", "w"), indent=1)
