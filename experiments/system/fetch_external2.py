# fetch_external2.py — overnight "grow the real evidence" fetch (2026-12-09). Licences confirmed on each record/card:
#   CRIA other 14 tasks (Joringell/CRIA, CC BY 4.0): parquet data + meta only, no videos (~0.6 GB)
#   AURSAD (Zenodo 4487072, CC BY 4.0, Leporowski, Tola, Hansen): AURSAD.h5 only (6.4 GB; the .pkl is a duplicate)
#   UR5-Fail train (paulpacaud/ur5fail_train_dataset, Apache 2.0): records + execution metadata (246 MB)
#   Mitrevski handle grasping failures (Zenodo 4603347, CC BY 4.0): 122 MB
#   CERTH SnapFit force profiles (Zenodo 1209203, CC BY 4.0): 3.4 MB
#   COFFAIL (Zenodo 18212316, CC BY 4.0, Mitrevski, Salunke): all per-skill zips + annotations (14.1 GB) — last
# Resumable (skips finished files; .part files resumed by re-download). One file at a time. SHA-256 manifest at the end.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, json, time, hashlib, urllib.request
UA = {"User-Agent": "research-client"}; RAW = "runs/system/raw"
def get_json(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={**UA, "Accept": "application/json"}), timeout=120))
def fetch(u, dst):
    if os.path.exists(dst): return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    for k in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600) as r, open(dst + ".part", "wb") as f:
                while (b := r.read(1 << 20)): f.write(b)
            os.replace(dst + ".part", dst); return
        except Exception as e: print("retry", dst, e, flush=True); time.sleep(20 * (k + 1))
    print("FAILED", dst, flush=True)
def hf_tree(repo, path): return [x["path"] for x in get_json(f"https://huggingface.co/api/datasets/{repo}/tree/main/{path}?recursive=true") if x["type"] == "file"]
def zen(rec): return [(f["key"], f["links"]["self"]) for f in get_json(f"https://zenodo.org/api/records/{rec}")["files"]]
jobs = []
for c, ts in (("wipe", ["wipe_board", "wipe_bowl", "wipe_vase"]), ("press", ["press_bottle", "press_seal", "press_switch1", "press_switch2"]),
              ("path", ["pushc", "pushi", "zipper"]), ("articulated", ["microwave", "open_box", "open_box2", "pull_drawer"])):
    for t in ts:
        for sub in ("data", "meta"): jobs += [(f"https://huggingface.co/datasets/Joringell/CRIA/resolve/main/{p}", f"{RAW}/cria/{p}") for p in hf_tree("Joringell/CRIA", f"{c}/{t}/{sub}")]
jobs += [(u, f"{RAW}/aursad/{k}") for k, u in zen(4487072) if k.endswith(".h5")]
jobs += [(f"https://huggingface.co/datasets/paulpacaud/ur5fail_train_dataset/resolve/main/{p}", f"{RAW}/ur5fail_train/{p}") for p in ("records.tar.gz", "metadata_execution.jsonl", "README.md")]
jobs += [(u, f"{RAW}/mitrevski_grasp/{k}") for k, u in zen(4603347)]
jobs += [(u, f"{RAW}/snapfit/{k}") for k, u in zen(1209203)]
# COFFAIL (14.1 GB) is NOT fetched here: disk is tight (26 GB free on 2026-12-09); it gets a zip-at-a-time step that keeps features only
print(len(jobs), "files", flush=True)
for i, (u, d) in enumerate(jobs):
    fetch(u, d)
    if i % 50 == 0 or d.endswith((".h5", ".zip", ".tar.gz")): print("ok", i, d, flush=True)
man = {d: hashlib.sha256(open(d, "rb").read()).hexdigest() for _, d in jobs if os.path.exists(d) and os.path.getsize(d) < 3e9}
json.dump(man, open(f"{RAW}/MANIFEST_external2.json", "w"), indent=0); print("DONE", flush=True)
