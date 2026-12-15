# fetch_droid_cells.py — per-cell proof (overnight Dec 7): 3 non-exam DROID labs, 300 failure + 400 success episodes each.
# Keeps only features + label + scene_id; raw files deleted. Exam episodes are refused. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, time, tempfile, numpy as np, requests, h5py
from concurrent.futures import ThreadPoolExecutor
sys.argv = ["x"]; exec(open("experiments/goal06/seal_exam.py").read().split("# 1. REASSEMBLE")[0])   # API, gcs_list, sha
SEED = 20261207; OUT = "runs/g4/cells"; os.makedirs(OUT, exist_ok=True)
exam = set(json.load(open("runs/g4/exam.json"))["droid"].keys())
cand = ["CLVR", "ILIAD", "IPRL", "RAIL", "TRI", "RPL"]; assert not (set(cand) & exam)
r = np.random.default_rng(SEED); labs = [cand[i] for i in r.permutation(len(cand))[:3]]; print("labs", labs, flush=True)
BASE = "https://storage.googleapis.com/gresearch/"

def feats(path):
    with h5py.File(path, "r") as f:
        o = f["observation/robot_state"]; jp, jv, mt = o["joint_positions"][()], o["joint_velocities"][()], o["motor_torques_measured"][()]
        g, cp = o["gripper_position"][()].reshape(-1), o["cartesian_position"][()]
        t = f["observation/timestamp/robot_state/robot_timestamp_seconds"][()] + 1e-9 * f["observation/timestamp/robot_state/robot_timestamp_nanos"][()]
    T = len(g); dt = max((t[-1] - t[0]) / max(T - 1, 1), 1e-3); k1 = max(2, int(round(1.0 / dt)))   # ~1 s at the end
    def st(v): v = np.asarray(v, float); return [v.max(), v.min(), v.mean(), v.std(), v[0], v[-1], np.abs(np.diff(v)).max() if len(v) > 1 else 0.0]
    f_ = []
    for j in range(7): f_ += st(jp[:, j]) + [np.abs(jv[:, j]).max(), np.abs(mt[:, j]).max(), np.abs(mt[:, j]).mean()]
    f_ += st(g) + st(cp[:, 2]) + st(np.linalg.norm(np.diff(cp[:, :3], axis=0), axis=1) / dt if T > 1 else [0.0])
    f_ += [t[-1] - t[0], T, g[-1] - g[-min(k1, T)], cp[-1, 2] - cp[-min(k1, T), 2]]   # last two = end-of-episode change (r7 P analogue)
    up = np.concatenate([jp.max(0), np.abs(jv).max(0), np.abs(mt).max(0), [g.max(), cp[:, 2].max(), t[-1] - t[0], g[-1], cp[-1, 2]]])
    lo = np.concatenate([jp.min(0), [g.min(), cp[:, 2].min(), g[-1], cp[-1, 2]]])
    return np.array(f_, float), up, lo

def one(mp):
    folder = mp.rsplit("/", 1)[0]
    for a in range(3):
        try:
            meta = requests.get(BASE + mp, timeout=60).json(); rr = requests.get(BASE + folder + "/trajectory.h5", timeout=120)
            if rr.status_code == 404: return mp, None, "missing"
            rr.raise_for_status()
            with tempfile.NamedTemporaryFile(suffix=".h5", dir=OUT) as tf:
                tf.write(rr.content); tf.flush(); fv = feats(tf.name)
            return mp, (fv, bool(meta["success"]), str(meta.get("scene_id")), meta.get("current_task", "")), "ok"
        except Exception as e: err = f"{type(e).__name__}: {e}"; time.sleep(2 ** a)
    return mp, None, err

for lab in labs:
    if os.path.exists(f"{OUT}/{lab}.npz"): continue
    t0 = time.time(); fl = gcs_list(f"robotics/droid_raw/1.0.1/{lab}/failure/", f"robotics/droid_raw/1.0.1/{lab}/failure/**/metadata_*.json")
    sl = gcs_list(f"robotics/droid_raw/1.0.1/{lab}/success/", f"robotics/droid_raw/1.0.1/{lab}/success/**/metadata_*.json")
    pick = sorted(r.choice(sorted(fl), 300, replace=False).tolist() + r.choice(sorted(sl), 400, replace=False).tolist())
    with ThreadPoolExecutor(6) as ex: res = list(ex.map(one, pick))
    ok = [(m, v) for m, v, s in res if v is not None]
    np.savez(f"{OUT}/{lab}.npz", path=np.array([m for m, _ in ok]), X=np.stack([v[0][0] for _, v in ok]), up=np.stack([v[0][1] for _, v in ok]),
             lo=np.stack([v[0][2] for _, v in ok]), success=np.array([v[1] for _, v in ok]), scene=np.array([v[2] for _, v in ok]))
    print(lab, "ok", len(ok), "failed", len(res) - len(ok), f"{time.time()-t0:.0f}s", flush=True)
print("DONE")
