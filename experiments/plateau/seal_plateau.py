# seal_plateau.py — move the sealed labs' feature files out of cells_all as soon as they land; record SHA-256 (files + sorted
# episode-path lists) in runs/g4/sealed/MANIFEST.json and experiments/EXAM.md. Reads paths only (no features, no labels).
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import hashlib, json, os, shutil, time, numpy as np
S = "runs/g4/sealed"; os.makedirs(S, exist_ok=True); LABS = ("ILIAD", "IPRL"); man = {"files": {}, "episode_lists": {}, "n_episodes": {}}
for lab in LABS:
    src = f"runs/g4/cells_all/{lab}.npz"
    while not os.path.exists(src): time.sleep(20)
    time.sleep(5)                                          # let the writer finish
    shutil.move(src, f"{S}/{lab}.npz")
    if os.path.exists(f"runs/g4/cells_all/{lab}_missing.json"): shutil.move(f"runs/g4/cells_all/{lab}_missing.json", f"{S}/{lab}_missing.json")
    paths = sorted(str(p) for p in np.load(f"{S}/{lab}.npz")["path"])
    man["files"][f"{lab}.npz"] = hashlib.sha256(open(f"{S}/{lab}.npz", "rb").read()).hexdigest()
    man["episode_lists"][lab] = hashlib.sha256("\n".join(paths).encode()).hexdigest(); man["n_episodes"][lab] = len(paths)
    json.dump(man, open(f"{S}/MANIFEST.json", "w"), indent=1); print("sealed", lab, len(paths), flush=True)
with open("experiments/EXAM.md", "a") as f:
    f.write("\n## Plateau seal (2026-12-07): DROID ILIAD + IPRL, never scored\n\nOnly `experiments/plateau/final_sealed_run.py` may read these, once, at the end; "
            "`experiments/plateau/check_seal.py` fails otherwise.\n\n| lab | episodes | sha256 of the sorted episode-path list | sha256 of the feature file |\n|---|---|---|---|\n")
    for lab in LABS: f.write(f"| {lab} | {man['n_episodes'][lab]} | `{man['episode_lists'][lab]}` | `{man['files'][lab + '.npz']}` |\n")
print("DONE")
