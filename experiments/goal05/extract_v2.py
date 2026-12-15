# extract_v2.py — Goal 05: per segment, end-effector pose (7) + joint positions (7) on the same 128-step grid,
# plus a 1 s post-action window (16 steps) of F(3), T(3), gripper(2), pose(7). Same streaming/resume as extract_local.py.
# Streams one recording at a time from the TU Wien zip (HTTP range requests), keeps only per-segment
# 128-step resampled sequences (22 channels), deletes the raw .h5. Resumable. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, time, shutil, shutil as _sh
import numpy as np, pandas as pd, h5py
from remotezip import RemoteZip

DATA_URL = "https://researchdata.tuwien.ac.at/records/0ewrv-8cb44/files/data.zip?download=1"
OUT = sys.argv[1] if len(sys.argv) > 1 else "runs/g4/seq2"
TMP = os.path.join(os.path.dirname(OUT), "tmp"); os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)
L = 128
CH = [("measured_force", 3), ("measured_torque", 3), ("gripper_positions", 2), ("joint_velocities", 7), ("joint_efforts", 7)]

def as_str(v):
    v = v[()] if hasattr(v, "shape") or hasattr(v, "dtype") else v
    if isinstance(v, np.ndarray): v = v.tolist()
    if isinstance(v, (list, tuple)) and len(v) == 1: v = v[0]
    return v.decode() if isinstance(v, bytes) else str(v)

def as_scalar(v):
    v = v[()]
    if isinstance(v, np.ndarray): v = v.reshape(-1)[0]
    if isinstance(v, bytes): v = v.decode()
    if isinstance(v, str): return v.strip().lower() in ("true", "1", "yes")
    return float(v)

def align_units(t, ts):
    lo, hi = ts.min(), ts.max()
    for s in (1, 1e-9, 1e-6, 1e-3, 1e3, 1e6, 1e9):
        if lo - 1 <= t * s <= hi + 1: return t * s
    return None

CH2 = [("pose", 7), ("joint_positions", 7)]
POST = [("measured_force", 3), ("measured_torque", 3), ("gripper_positions", 2), ("pose", 7)]
LP, POST_S = 16, 1.0

def seq_file(h5_path, name):
    with h5py.File(h5_path, "r") as f:
        rs, T = f["robot_state"], f["timestamps"]
        get = lambda k: (np.asarray(rs[k][()], float), np.asarray(T[k][()], float).reshape(-1))
        ref = get("measured_force")[1]; sig2 = [get(k) for k, _ in CH2]; sigp = [get(k) for k, _ in POST]
        g = f["segments_info"]; out, post, meta = [], [], []
        for k in sorted(g.keys(), key=lambda s: (len(s), s)):
            if not isinstance(g[k], h5py.Group) or not all(x in g[k] for x in ("start", "end", "success")): continue
            s = g[k]; a, b = align_units(as_scalar(s["start"]), ref), align_units(as_scalar(s["end"]), ref)
            if a is None or b is None or b <= a: continue
            grid = a + (b - a) * np.linspace(0, 1, L)
            gp = b + POST_S * np.linspace(0, 1, LP)          # timestamps are in seconds (segment durations ~2-30 s)
            def interp(sigs, gr):
                cols = []
                for arr, ts in sigs:
                    o = np.argsort(ts)
                    for j in range(arr.shape[1]): cols.append(np.interp(gr, ts[o], arr[o, j]))
                return np.stack(cols, 1)
            out.append(interp(sig2, grid)); post.append(interp(sigp, gp))
            meta.append(dict(file=name, seg=k, post_valid=bool(gp[-1] <= ref.max())))
    np.savez_compressed(f"{OUT}/{name}.npz", seq2=np.stack(out).astype(np.float32) if out else np.zeros((0, L, 14), np.float32),
                        post=np.stack(post).astype(np.float32) if post else np.zeros((0, LP, 15), np.float32))
    pd.DataFrame(meta).to_csv(f"{OUT}/{name}.csv", index=False)
    return len(out)

def du_gb(p):
    return sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(p) for f in fs) / 1e9

if __name__ == "__main__":
    t0 = time.time()
    with RemoteZip(DATA_URL) as z:
        members = sorted(m for m in z.namelist() if m.endswith(".h5")); print(len(members), "members", flush=True)
        if "--reverse" in sys.argv: members = members[::-1]   # a second worker can run from the other end
        for m in members:
            name = os.path.basename(m)[:-3]
            if os.path.exists(f"{OUT}/{name}.npz"): continue
            p = os.path.join(TMP, f"cur_{os.getpid()}.h5"); t1 = time.time()
            for attempt in range(4):
                try:
                    with z.open(m) as src, open(p, "wb") as dst: shutil.copyfileobj(src, dst, 1 << 22)
                    n = seq_file(p, name); break
                except Exception as e:
                    print(f"{name}: attempt {attempt+1} failed: {type(e).__name__}: {e}", flush=True); time.sleep(5 * 2 ** attempt); n = None
                finally:
                    if os.path.exists(p): os.remove(p)
            print(f"{name}: {n} segs {time.time()-t1:.0f}s | out {du_gb(OUT):.3f} GB | free {_sh.disk_usage('/').free/1e9:.0f} GB", flush=True)
    print("DONE", round(time.time() - t0), "s", flush=True)
