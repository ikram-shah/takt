# fetch_external.py — fetch the two approved external datasets (licences checked on their dataset cards 2026-12-07):
#   CRIA (Joringell/CRIA, CC BY 4.0): insertion tasks only, parquet data + meta (no videos), ~161 MB.
#   UR5-Fail (paulpacaud/Guardian-FailCoT-OOD-datasets, Apache 2.0): ur5fail_test records + execution metadata only, ~82 MB.
# Files go to runs/system/raw/ (git-ignored); a manifest with SHA-256 per file is written next to them.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, json, hashlib, time, urllib.request
UA = {"User-Agent": "research-client"}; RAW = "runs/system/raw"
def get_json(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))
def fetch(repo, path, dst):
    if os.path.exists(dst): return
    os.makedirs(os.path.dirname(dst), exist_ok=True); u = f"https://huggingface.co/datasets/{repo}/resolve/main/{path}"
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r, open(dst + ".part", "wb") as f:
                while (b := r.read(1 << 20)): f.write(b)
            os.replace(dst + ".part", dst); return
        except Exception as e: print("retry", path, e, flush=True); time.sleep(5 * (k + 1))
    raise RuntimeError(path)
def tree(repo, path): return [x["path"] for x in get_json(f"https://huggingface.co/api/datasets/{repo}/tree/main/{path}?recursive=true") if x["type"] == "file"]
jobs = []
for t in ("insert_ni", "insert_plug_2", "insert_plug_3", "insert_typec"):
    for sub in ("data", "meta"): jobs += [("Joringell/CRIA", p, f"{RAW}/cria/{p}") for p in tree("Joringell/CRIA", f"insert/{t}/{sub}")]
for p in ("ur5fail_test/records.tar.gz", "ur5fail_test/metadata_execution.jsonl"): jobs.append(("paulpacaud/Guardian-FailCoT-OOD-datasets", p, f"{RAW}/ur5fail/{p}"))
print(len(jobs), "files", flush=True)
for i, (r, p, d) in enumerate(jobs):
    fetch(r, p, d)
    if i % 100 == 0: print(i, p, flush=True)
man = {d: hashlib.sha256(open(d, "rb").read()).hexdigest() for _, _, d in jobs}
json.dump(man, open(f"{RAW}/MANIFEST.json", "w"), indent=0); print("DONE", len(man), "files", round(sum(os.path.getsize(d) for d in man) / 1e6, 1), "MB", flush=True)
