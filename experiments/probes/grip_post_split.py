# grip_post_split.py — post-step gripper signal: effort (new) vs velocity (new) vs position change (r3 had position).
# post window cols in the grip family: 15 effort mean, 16 effort last 10%, 17 |effort| max, 18 |velocity| max, 19 position change.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, os, json, numpy as np
sys.argv = [sys.argv[0]]; sys.path.insert(0, os.path.dirname(__file__))
exec(open(os.path.join(os.path.dirname(__file__), "probe_eval.py")).read().split("res = {")[0])
G = np.stack([feats[M.id[i]]["grip"] for i in rows])
S = {"post effort (15-17)": [15, 16, 17], "post velocity (18)": [18], "post position change (19)": [19], "post effort+velocity (15-18)": [15, 16, 17, 18]}
out = {}
for k, c in S.items():
    Xg = np.hstack([G[:, c], VOH[rows]]); out[k] = score(Xg, yy); out[k + " +base"] = score(np.hstack([base, Xg]), yy)
for k, v in out.items(): print(f"{k:40s}", v)
json.dump(out, open("runs/probes/grip_post_split.json", "w"), indent=1)
