# seal_exam.py — Goal 06: fix the hidden exam BEFORE any goal06 tuning. Writes experiments/EXAM.md (lists + SHA-256).
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import hashlib, json, sys, time, urllib.parse, numpy as np, requests

API = "https://storage.googleapis.com/storage/v1/b/gresearch/o"
SEED = 20261206
def sha(lines): return hashlib.sha256("\n".join(lines).encode()).hexdigest()

def gcs_list(prefix, glob):
    out, tok = [], None
    while True:
        p = {"prefix": prefix, "matchGlob": glob, "fields": "items(name,size),nextPageToken", "maxResults": 1000}
        if tok: p["pageToken"] = tok
        for a in range(4):
            try: d = requests.get(API, params=p, timeout=60).json(); break
            except Exception: time.sleep(2 ** a)
        out += [i["name"] for i in d.get("items", [])]; tok = d.get("nextPageToken")
        if not tok: return out

# 1. REASSEMBLE: the existing locked test
txt = open("experiments/LOCKED_TEST.md").read()
rids = [l.strip() for l in txt.split("## Test segment ids")[1].split("```")[1].splitlines() if l.strip()]
assert len(rids) == 261 and sha(sorted(rids)) == "364cbc9ef529f0bb41c2be88982491cfcc73ad92064bfbdf1019159110ad9460"

# 2. Handover: robot Kinova Gen3 held out whole (all splits)
hov = []
for s in ("train", "val", "test"):
    z = np.load(f"runs/g4/handover/{s}.npz"); hov += [f"{s}/{n}" for n, r in zip(z["names"], z["robot"]) if r == "Kinova Gen3"]
hov = sorted(hov)

# 3. DROID raw 1.0.1: labs with >= 200 failures and >= 400 successes; 4 labs by seeded permutation;
#    per lab 150 failures + 150 eval successes + 50 calibration successes (disjoint), episodes chosen by seed.
labs = ["AUTOLab", "CLVR", "GuptaLab", "ILIAD", "IPRL", "IRIS", "PennPAL", "RAD", "RAIL", "REAL", "RPL", "TRI", "WEIRD"]
eps = {}
for lab in labs:
    for oc in ("failure", "success"):
        names = gcs_list(f"robotics/droid_raw/1.0.1/{lab}/{oc}/", f"robotics/droid_raw/1.0.1/{lab}/{oc}/**/metadata_*.json")
        eps[(lab, oc)] = sorted(names); print(lab, oc, len(names), flush=True)
elig = [l for l in labs if len(eps[(l, "failure")]) >= 200 and len(eps[(l, "success")]) >= 400]
r = np.random.default_rng(SEED); pick = [elig[i] for i in r.permutation(len(elig))[:4]]
droid = {}
for lab in pick:
    f = eps[(lab, "failure")]; s = eps[(lab, "success")]
    fi = r.choice(len(f), 150, replace=False); si = r.choice(len(s), 200, replace=False)
    droid[lab] = dict(failure=sorted(f[i] for i in fi), success_eval=sorted(s[i] for i in si[:150]), success_calib=sorted(s[i] for i in si[150:]))
dl = sorted(x for v in droid.values() for k in v for x in v[k])
counts = {lab: {oc: len(eps[(lab, oc)]) for oc in ("failure", "success")} for lab in labs}

H = dict(reassemble=sha(sorted(rids)), handover_kinova=sha(hov), droid=sha(dl))
with open("experiments/EXAM.md", "w") as fo:
    fo.write(f"""# EXAM (Goal 06) — sealed {time.strftime('%Y-%m-%d %H:%M')}. Never train, tune or look at results on these until the final run; run once.

Selection made by `experiments/goal06/seal_exam.py` (seed {SEED}) before any Goal 06 tuning.

| part | what | n | sha256 of the sorted list (joined by \\n) |
|---|---|---|---|
| REASSEMBLE | the Goal 02 locked test (4 parts x 37 sessions) | {len(rids)} segments | `{H['reassemble']}` |
| Handover | robot **Kinova Gen3**, all splits, held out whole | {len(hov)} trials | `{H['handover_kinova']}` |
| DROID raw 1.0.1 | labs {', '.join(pick)}; per lab 150 failure + 150 success (eval) + 50 success (calibration only) | {len(dl)} episodes | `{H['droid']}` |

Prior exposure, stated plainly: the REASSEMBLE locked test was already used once each for R9 (Goal 02), G3 (Goal 04) and
the Goal 05 layered final. Kinova Gen3 results were already seen in aggregate (Goal 04 item 3, Goal 05 Handover per-robot).
DROID: no results seen; only folder listings (counts) were read.

DROID eligible labs (>= 200 failures, >= 400 successes): {', '.join(elig)}. Episode counts per lab (metadata files found):
{json.dumps(counts)}

## REASSEMBLE ids
```
""" + "\n".join(sorted(rids)) + "\n```\n\n## Handover Kinova Gen3 trials\n```\n" + "\n".join(hov) + "\n```\n\n## DROID metadata paths\n```\n" + "\n".join(dl) + "\n```\n")
json.dump(dict(hashes=H, droid=droid, picked=pick), open("runs/g4/exam.json", "w"), indent=1)
print(H, pick)
