# extract_handover.py — stream Handover Failure Detection (Zenodo 10708763, CC BY 4.0) splits once, keep only
# wrench + timestamps + task_info per trial (resampled to 128 steps), plus outcome labels. Nothing else is stored.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import io, os, sys, json, tarfile, time
import numpy as np, requests

ZB = "https://zenodo.org/records/10708763/files/"
OUT = sys.argv[1] if len(sys.argv) > 1 else "runs/g4/handover"; os.makedirs(OUT, exist_ok=True)
SPLITS = [("test", "test_set.tar.gz", "test_labels.tar.gz"), ("val", "val_set.tar.gz", "val_labels.tar.gz"),
          ("train", "training_set.tar.gz", "training_labels.tar.gz")]
L = 128

def stream_tar(url, want):
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status(); r.raw.decode_content = True
        with tarfile.open(fileobj=r.raw, mode="r|gz") as tf:
            for m in tf:
                if m.isfile() and want(m.name): yield m, tf.extractfile(m).read()

for split, data_f, lab_f in SPLITS:
    out_p = f"{OUT}/{split}.npz"
    if os.path.exists(out_p): print(split, "exists"); continue
    t0 = time.time()
    labels = {os.path.basename(m.name)[:-5]: json.loads(b) for m, b in stream_tar(ZB + lab_f + "?download=1", lambda n: n.endswith(".json"))}
    keep = {}
    for m, b in stream_tar(ZB + data_f + "?download=1",
                           lambda n: os.path.basename(n) in ("wrench.npy", "wrench_ts.npy", "task_info.json")):
        tr = os.path.basename(os.path.dirname(m.name)); bn = os.path.basename(m.name)
        keep.setdefault(tr, {})[bn] = json.loads(b) if bn.endswith(".json") else np.load(io.BytesIO(b))
    names, X, dur, robot, task, outcome = [], [], [], [], [], []
    for tr, d in sorted(keep.items()):
        if not all(k in d for k in ("wrench.npy", "wrench_ts.npy", "task_info.json")) or tr not in labels: print("skip", tr, list(d)); continue
        w, ts = d["wrench.npy"].astype(float), d["wrench_ts.npy"].astype(float).reshape(-1)
        o = np.argsort(ts); w, ts = w[o], ts[o]; grid = np.linspace(ts[0], ts[-1], L)
        X.append(np.stack([np.interp(grid, ts, w[:, j]) for j in range(6)], 1)); names.append(tr); dur.append(ts[-1] - ts[0])
        robot.append(d["task_info.json"]["robot"]); task.append(d["task_info.json"]["task"]); outcome.append(int(labels[tr]["outcome"]))
    np.savez_compressed(out_p, X=np.stack(X).astype(np.float32), names=np.array(names), dur=np.array(dur), robot=np.array(robot),
                        task=np.array(task), outcome=np.array(outcome))
    print(split, len(names), "trials,", sum(o != 0 for o in outcome), "failures,", round(time.time() - t0), "s", flush=True)
print("DONE")
