# sensor_gap.py — for every robot-valid miss (B0 flags, 1% point), name the signal that would close it (lever 5). Counts.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, collections, numpy as np
_a = sys.argv; sys.argv = ["percell.py"]; exec(open("experiments/overnight/percell.py").read().split("out = {}")[0]); sys.argv = _a
z = np.load(ROOT + "/plateau_v2/B0f_R_flags.npz"); rows, f1 = z["rows"], z["f1"]; fl = dict(zip(rows, f1))
order = M.sort_values(["file", "segi"]).index.to_numpy(); nxt = {}
for i in range(len(order) - 1):
    a, b = order[i], order[i + 1]
    if M.file[a] == M.file[b]: nxt[a] = b
gap = collections.Counter(); per = []
for r in rows:
    if Y[r] == 0 or fl[r]: continue
    n = nxt.get(r); retried = n is not None and OBJ[n] == OBJ[r] and (VERB[n] == VERB[r] or (VERB[n] == "pick" and VERB[r] in ("insert", "place")))
    if VERB[r] == "other": g = "label: 'No action' cannot fail (label noise)"
    elif retried: g = "post-step state of the part (seated / in hand): a verify tap or a camera on the part; today only the operator's retry shows it"
    elif VERB[r] == "place": g = "post-release state of the placed part (camera on the fixture or a part-present sensor)"
    else: g = "no tested signal separates it (force, joints, gripper, Chronos and wrist-camera embeddings all tried or pending)"
    gap[g] += 1; per.append(dict(id=M.id[r], text=M.text[r], gap=g))
res = {"REASSEMBLE (B0, 1% point)": dict(misses=int(sum(gap.values())), by_signal=dict(gap))}
# HSR (B0 HSR model flags recomputed as in real_rounds_v2 B0 is not saved -> use the cross-check outcome breakdown at the 5% cut for types)
ea = json.load(open("experiments/evidence/cross_check/error_analysis.json"))["HSR"]
res["Handover HSR (cross-check misses, 5% cut)"] = dict(misses=ea["misses"], by_task_outcome=ea["by_task_outcome"],
    signal={"robot->human drop (object falls after the robot let go)": "a scene camera with the evidence region cropped, or receiver-side sensing; the robot's wrist F/T and joints cannot see it",
            "human->robot drop / no grasp": "finger contact or force sensing in the robot hand (HSR records hand joint angle only)"})
res["DROID (all labs)"] = dict(signal="a wrist force/torque sensor (force-sensed cells catch 74-80% at the 5% cut, proprioception-only cells 50%), or task-aware camera checks")
json.dump(dict(summary=res, reassemble_misses=per), open("experiments/evidence/plateau_v2/sensor_gap.json", "w"), indent=1)
print(json.dumps(res, indent=1))
