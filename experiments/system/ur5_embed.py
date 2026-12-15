# ur5_embed.py — UR5-Fail (Pacaud et al. 2026, Apache 2.0): frozen DINOv2-small CLS embeddings of the BEFORE and AFTER image of
# each subtask, 3 views each -> runs/system/raw/ur5fail/emb.npz. Untrusted archive: extracted into its own directory, read as data.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, json, tarfile
import numpy as np, torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModel
R = "runs/system/raw/ur5fail/ur5fail_test"; X = "runs/system/raw/ur5fail/extract"
if not os.path.exists(X):
    os.makedirs(X)
    with tarfile.open(f"{R}/records.tar.gz") as tf:
        for m in tf.getmembers():
            if m.isfile() and m.name.lower().endswith(".png") and ".." not in m.name and not m.name.startswith("/"): tf.extract(m, X, filter="data")
files = {}
for root, _, fs in os.walk(X):
    for f in fs: files["/".join(os.path.join(root, f).split("/")[-4:])] = os.path.join(root, f)
torch.set_num_threads(2); proc = AutoImageProcessor.from_pretrained("facebook/dinov2-small"); net = AutoModel.from_pretrained("facebook/dinov2-small").eval()
L = [json.loads(l) for l in open(f"{R}/metadata_execution.jsonl")]; E, keep = [], []
for i, r in enumerate(L):
    ims = []
    for p in r["images"]:
        k = "/".join(p.split("/")[-4:]); ims.append(files.get(k) or files.get("/".join(p.split("/")[-3:])))
    if any(x is None for x in ims): print("missing images for", i, r["images"][0]); continue
    # the 6 images are listed BEFORE (3 views) then AFTER (3 views); in a few samples both triples are the same files (no change visible; counted)
    order = list(range(6)); same = r["images"][:3] == r["images"][3:]; n_same = globals().get("n_same", 0) + int(same); globals()["n_same"] = n_same
    imgs = [Image.open(ims[j]).convert("RGB") for j in order]
    with torch.no_grad(): e = net(**proc(images=imgs, return_tensors="pt")).last_hidden_state[:, 0].numpy()
    E.append(e.reshape(2, 3, 384)); keep.append(i)
np.savez_compressed("runs/system/raw/ur5fail/emb.npz", emb=np.stack(E).astype(np.float32), idx=np.array(keep))
print("UR5-Fail embedded", len(keep), "of", len(L), "| before == after files:", globals().get("n_same", 0))
