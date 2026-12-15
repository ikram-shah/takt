# fetch_droid_exam.py — download the sealed DROID exam episodes (EXAM.md), keep only the locked features, delete raw files.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, json, hashlib, tempfile, numpy as np, requests, h5py
from concurrent.futures import ThreadPoolExecutor
E = json.load(open("runs/g4/exam.json")); OUT = "runs/g4/exam"; os.makedirs(OUT, exist_ok=True)
allp = sorted(x for v in E["droid"].values() for k in v for x in v[k])
assert hashlib.sha256("\n".join(allp).encode()).hexdigest() == E["hashes"]["droid"]
BASE = "https://storage.googleapis.com/gresearch/"

def feats(path):
    with h5py.File(path, "r") as f:
        o = f["observation/robot_state"]; jp, jv, mt = o["joint_positions"][()], o["joint_velocities"][()], o["motor_torques_measured"][()]
        g, cp = o["gripper_position"][()].reshape(-1), o["cartesian_position"][()]
        t = f["observation/timestamp/robot_state/robot_timestamp_seconds"][()] + 1e-9 * f["observation/timestamp/robot_state/robot_timestamp_nanos"][()]
    dt = max((t[-1] - t[0]) / max(len(t) - 1, 1), 1e-3); sp = np.linalg.norm(cp[-1, :3] - cp[-4, :3]) / (3 * dt) if len(cp) > 4 else 0.0
    up = np.concatenate([jp.max(0), np.abs(jv).max(0), np.abs(mt).max(0), [g.max(), cp[:, 2].max(), sp, t[-1] - t[0], g[-1], cp[-1, 2]]])
    lo = np.concatenate([jp.min(0), [g.min(), cp[:, 2].min(), g[-1], cp[-1, 2]]])
    return up, lo

def one(mp):
    folder = mp.rsplit("/", 1)[0]; url = BASE + folder + "/trajectory.h5"
    for a in range(3):
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 404: return mp, None, "missing"
            r.raise_for_status()
            with tempfile.NamedTemporaryFile(suffix=".h5", dir=OUT) as tf:
                tf.write(r.content); tf.flush(); up, lo = feats(tf.name)
            return mp, (up, lo), "ok"
        except Exception as e: err = f"{type(e).__name__}: {e}"
    return mp, None, err

roles = {x: (lab, k) for lab, v in E["droid"].items() for k in v for x in v[k]}
with ThreadPoolExecutor(6) as ex: res = list(ex.map(one, allp))
ok = [(mp, f) for mp, f, s in res if f is not None]; bad = [(mp, s) for mp, f, s in res if f is None]
np.savez(f"{OUT}/droid.npz", path=np.array([m for m, _ in ok]), lab=np.array([roles[m][0] for m, _ in ok]),
         role=np.array([roles[m][1] for m, _ in ok]), up=np.stack([f[0] for _, f in ok]), lo=np.stack([f[1] for _, f in ok]))
json.dump(bad, open(f"{OUT}/droid_missing.json", "w"), indent=1)
print("ok", len(ok), "missing/failed", len(bad), {s: sum(1 for _, x in bad if x == s) for s in set(x for _, x in bad)})
