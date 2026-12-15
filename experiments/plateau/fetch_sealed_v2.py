# fetch_sealed_v2.py — fresh REAL sealed set (plateau v2): DROID episodes from AUTOLab, REAL, WEIRD, RAD that are NOT in the goal06
# exam list; per lab up to 500 failures + 500 successes (seed 20261208). Features only, straight into runs/g4/sealed_v2/.
# Prints episode counts only. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, glob, hashlib, numpy as np
src = open("experiments/overnight/fetch_droid_cells.py").read()
exec(src.split("for lab in labs:")[0].replace('labs = [cand[i] for i in r.permutation(len(cand))[:3]]; print("labs", labs, flush=True)', "").replace('assert not (set(cand) & exam)', 'pass'))
from concurrent.futures import ThreadPoolExecutor
EXAM = json.load(open("runs/g4/exam.json")); used = {x for v in EXAM["droid"].values() for k in v for x in v[k]}
OUT2 = "runs/g4/sealed_v2"; rs = np.random.default_rng(20261208); man = {"files": {}, "n": {}}
for lab in ("AUTOLab", "REAL", "WEIRD", "RAD"):
    fl = [m for m in sorted(gcs_list(f"robotics/droid_raw/1.0.1/{lab}/failure/", f"robotics/droid_raw/1.0.1/{lab}/failure/**/metadata_*.json")) if m not in used]
    sl = [m for m in sorted(gcs_list(f"robotics/droid_raw/1.0.1/{lab}/success/", f"robotics/droid_raw/1.0.1/{lab}/success/**/metadata_*.json")) if m not in used]
    pick = sorted(rs.choice(fl, min(500, len(fl)), replace=False).tolist() + rs.choice(sl, min(500, len(sl)), replace=False).tolist())
    assert not (set(pick) & used)
    with ThreadPoolExecutor(8) as ex: res = list(ex.map(one, pick))
    ok = [(m, v) for m, v, s in res if v is not None]
    p = f"{OUT2}/{lab}.npz"
    np.savez(p, path=np.array([m for m, _ in ok]), X=np.stack([v[0][0] for _, v in ok]), up=np.stack([v[0][1] for _, v in ok]), lo=np.stack([v[0][2] for _, v in ok]),
             success=np.array([v[1] for _, v in ok]), scene=np.array([v[2] for _, v in ok]))
    man["files"][f"{lab}.npz"] = hashlib.sha256(open(p, "rb").read()).hexdigest(); man["n"][lab] = len(ok)
    json.dump(man, open(f"{OUT2}/MANIFEST.json", "w"), indent=1); print(lab, "episodes", len(ok), "missing", len(res) - len(ok), flush=True)
with open("experiments/EXAM.md", "a") as f:
    f.write("\n## Plateau v2 REAL sealed set (2026-12-08): DROID AUTOLab/REAL/WEIRD/RAD episodes NOT in the exam list\n\nRead only by `experiments/plateau/final_sealed_run_v2.py`, once; `experiments/plateau/check_seal_v2.py` fails otherwise.\n\n| lab | episodes | sha256 of the feature file |\n|---|---|---|\n")
    for lab in man["files"]: f.write(f"| {lab[:-4]} | {man['n'][lab[:-4]]} | `{man['files'][lab]}` |\n")
print("DONE")
