# chronos_embed.py — frozen Chronos-Bolt-small (Apache-2.0) embeddings of REASSEMBLE segments and HSR trials (dev data only).
# Per channel: mean-pooled encoder embedding (512) -> PCA 8 (unsupervised, fit on all rows of that dataset, no labels).
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, numpy as np, torch
from chronos import BaseChronosPipeline
from sklearn.decomposition import PCA
torch.set_num_threads(3)
P = BaseChronosPipeline.from_pretrained("amazon/chronos-bolt-small", device_map="cpu", torch_dtype=torch.float32)
def emb(series):   # (n, T) -> (n, 512)
    out = []
    for i in range(0, len(series), 512):
        with torch.no_grad(): e, _ = P.embed(torch.tensor(series[i:i + 512], dtype=torch.float32))
        out.append(e.mean(1).numpy())
    return np.concatenate(out)
def reduce(chs):
    return np.hstack([PCA(8, random_state=0).fit_transform(emb(c)) for c in chs])
exec(open("experiments/goal04/g4lib.py").read())
F, T = SEQ[:, :, 0:3], SEQ[:, :, 3:6]
chs = [F[:, :, i] for i in range(3)] + [T[:, :, i] for i in range(3)] + [np.linalg.norm(F, axis=2), SEQ[:, :, 6] + SEQ[:, :, 7], np.linalg.norm(SEQ[:, :, 8:15], axis=2)]
np.save(ROOT + "/chronos_reassemble.npy", reduce(chs).astype(np.float32)); print("REASSEMBLE done", len(M), flush=True)
Hs = {s: np.load(f"{ROOT}/handover/{s}.npz") for s in ("train", "val", "test")}
HX = np.concatenate([Hs[s]["X"][Hs[s]["robot"] == "Toyota HSR"] for s in ("train", "val", "test")])
hch = [HX[:, :, i] for i in range(6)] + [np.linalg.norm(HX[:, :, 0:3], axis=2), np.linalg.norm(HX[:, :, 3:6], axis=2)]
np.save(ROOT + "/chronos_hsr.npy", reduce(hch).astype(np.float32)); print("HSR done", len(HX), flush=True)
