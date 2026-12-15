# extract_handover_v2.py — Goal 05: as extract_handover.py, plus joint positions + efforts (resampled to 128). stream Handover Failure Detection (Zenodo 10708763, CC BY 4.0) splits once, keep only
# wrench + timestamps + task_info per trial (resampled to 128 steps), plus outcome labels. Nothing else is stored.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import io, os, sys, json, tarfile, time
import numpy as np, requests

ZB = "https://zenodo.org/records/10708763/files/"
OUT = sys.argv[1] if len(sys.argv) > 1 else "runs/g4/handover2"; os.makedirs(OUT, exist_ok=True)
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
                           lambda n: os.path.basename(n) in ("joint_positions.npy", "joint_efforts.npy", "joint_state_ts.npy")):
        tr = os.path.basename(os.path.dirname(m.name)); bn = os.path.basename(m.name)
        keep.setdefault(tr, {})[bn] = json.loads(b) if bn.endswith(".json") else np.load(io.BytesIO(b))
    names, X, dur, robot, task, outcome = [], [], [], [], [], []
    for tr, d in sorted(keep.items()):
        if not all(k in d for k in ("joint_positions.npy", "joint_efforts.npy", "joint_state_ts.npy")) or tr not in labels: print("skip", tr, list(d)); continue
        ts = d["joint_state_ts.npy"].astype(float).reshape(-1); o = np.argsort(ts); ts = ts[o]; grid = np.linspace(ts[0], ts[-1], L)
        jp, je = d["joint_positions.npy"].astype(float)[o], d["joint_efforts.npy"].astype(float)[o]
        X.append(np.concatenate([np.stack([np.interp(grid, ts, jp[:, j]) for j in range(jp.shape[1])], 1),
                                 np.stack([np.interp(grid, ts, je[:, j]) for j in range(je.shape[1])], 1)], 1)); names.append(tr)
        dur.append(ts[-1] - ts[0]); robot.append(""); task.append(""); outcome.append(int(labels[tr]["outcome"]))
    np.savez_compressed(out_p, X=np.array(X, dtype=object), names=np.array(names), dur=np.array(dur), robot=np.array(robot),
                        task=np.array(task), outcome=np.array(outcome))
    print(split, len(names), "trials,", sum(o != 0 for o in outcome), "failures,", round(time.time() - t0), "s", flush=True)
print("DONE")
