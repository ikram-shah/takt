# fetch_sealed_v3.py — fresh REAL v3 seal: DROID AUTOLab/REAL/WEIRD/RAD episodes in neither the exam list nor sealed_v2; up to 500 failures + 500
# successes per lab (seed 20261209). Features only, straight into runs/g4/sealed_v3/. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, glob, hashlib, numpy as np
src = open("experiments/overnight/fetch_droid_cells.py").read()
exec(src.split("for lab in labs:")[0].replace('labs = [cand[i] for i in r.permutation(len(cand))[:3]]; print("labs", labs, flush=True)', "").replace('assert not (set(cand) & exam)', 'pass'))
from concurrent.futures import ThreadPoolExecutor
EXAM = json.load(open("runs/g4/exam.json")); used = {x for v in EXAM["droid"].values() for k in v for x in v[k]}
for p in glob.glob("runs/g4/sealed_v2/*.npz"):
    if "sim" not in p: used |= set(np.load(p)["path"].tolist())
OUT3 = "runs/g4/sealed_v3"; rs = np.random.default_rng(20261209); man = {"files": {}, "n": {}}
for lab in ("AUTOLab", "REAL", "WEIRD", "RAD"):
    fl = [m for m in sorted(gcs_list(f"robotics/droid_raw/1.0.1/{lab}/failure/", f"robotics/droid_raw/1.0.1/{lab}/failure/**/metadata_*.json")) if m not in used]
    sl = [m for m in sorted(gcs_list(f"robotics/droid_raw/1.0.1/{lab}/success/", f"robotics/droid_raw/1.0.1/{lab}/success/**/metadata_*.json")) if m not in used]
    if len(fl) < 50: print(lab, "only", len(fl), "unused failures: skipped", flush=True); continue
    pick = sorted(rs.choice(fl, min(500, len(fl)), replace=False).tolist() + rs.choice(sl, min(500, len(sl)), replace=False).tolist()); assert not (set(pick) & used)
    with ThreadPoolExecutor(8) as ex: res = list(ex.map(one, pick))
    ok = [(m, v) for m, v, s in res if v is not None]; p = f"{OUT3}/{lab}.npz"
    np.savez(p, path=np.array([m for m, _ in ok]), X=np.stack([v[0][0] for _, v in ok]), up=np.stack([v[0][1] for _, v in ok]), lo=np.stack([v[0][2] for _, v in ok]),
             success=np.array([v[1] for _, v in ok]), scene=np.array([v[2] for _, v in ok]))
    man["files"][f"{lab}.npz"] = hashlib.sha256(open(p, "rb").read()).hexdigest(); man["n"][lab] = len(ok)
    json.dump(man, open(f"{OUT3}/MANIFEST.json", "w"), indent=1); print(lab, "episodes", len(ok), flush=True)
with open("experiments/EXAM.md", "a") as f:
    f.write("\n## Plateau v3 REAL sealed set (DROID exam-lab episodes outside the exam and sealed_v2)\n\n" + "\n".join(f"- {k}: {man['n'][k[:-4]]} episodes, sha256 `{v}`" for k, v in man["files"].items()) + "\n")
print("DONE")
