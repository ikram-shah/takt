# extract_hand_frames.py [--reverse] — REASSEMBLE wrist ("hand") camera frames at each segment's END (start, 50%, 90%, last frame of the
# step; nothing after the step), embedded with frozen DINOv2-small (Apache-2.0). Streams one recording at a time; raw files deleted.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, io, time, shutil, tempfile, numpy as np, h5py, cv2, torch
from remotezip import RemoteZip
from transformers import AutoImageProcessor, AutoModel
torch.set_num_threads(2)
URL = "https://researchdata.tuwien.ac.at/records/0ewrv-8cb44/files/data.zip?download=1"; OUT = "runs/g4/hand_emb"; os.makedirs(OUT, exist_ok=True)
proc = AutoImageProcessor.from_pretrained("facebook/dinov2-small"); net = AutoModel.from_pretrained("facebook/dinov2-small").eval()
exec(open("experiments/goal04/extract_local.py").read().split("def seq_file")[0].split("DATA_URL =")[0])   # imports only
def as_scalar(v):
    v = v[()]; v = v.reshape(-1)[0] if isinstance(v, np.ndarray) else v; return float(v) if not isinstance(v, (bytes, str)) else 0.0
def align(t, ts):
    lo, hi = ts.min(), ts.max()
    for s in (1, 1e-9, 1e-6, 1e-3, 1e3, 1e6, 1e9):
        if lo - 1 <= t * s <= hi + 1: return t * s
    return None
def one(path, name):
    with h5py.File(path, "r") as f:
        v = f["hand"][()]; v = v.tobytes() if isinstance(v, (np.ndarray, np.void)) else v
        vts = np.asarray(f["timestamps"]["hand"][()], float).reshape(-1); ref = np.asarray(f["timestamps"]["measured_force"][()], float).reshape(-1)
        g = f["segments_info"]; segs = []
        for k in sorted(g.keys(), key=lambda s: (len(s), s)):
            if not isinstance(g[k], h5py.Group) or not all(x in g[k] for x in ("start", "end", "success")): continue
            a, b = align(as_scalar(g[k]["start"]), ref), align(as_scalar(g[k]["end"]), ref)
            if a is None or b is None or b <= a: continue
            segs.append((k, a, b))
    with tempfile.NamedTemporaryFile(suffix=".mp4", dir=OUT) as tf:
        tf.write(v); tf.flush(); cap = cv2.VideoCapture(tf.name); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); E, keys = [], []
        for k, a, b in segs:
            ts = [a, a + 0.5 * (b - a), a + 0.9 * (b - a), b]; frames = []
            for t in ts:
                i = int(np.clip(np.searchsorted(vts, t), 0, n - 1)); cap.set(cv2.CAP_PROP_POS_FRAMES, i); ok, fr = cap.read()
                frames.append(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB) if ok else np.zeros((224, 224, 3), np.uint8))
            with torch.no_grad(): E.append(net(**proc(images=frames, return_tensors="pt")).last_hidden_state[:, 0].numpy()); keys.append(k)
        cap.release()
    np.savez(f"{OUT}/{name}.npz", seg=np.array(keys), emb=np.stack(E).astype(np.float32) if E else np.zeros((0, 4, 384), np.float32))
    return len(E)
t0 = time.time(); tmp = os.path.join(OUT, f"cur_{os.getpid()}.h5")
with RemoteZip(URL) as z:
    mem = sorted(m for m in z.namelist() if m.endswith(".h5"))
    if "--reverse" in sys.argv: mem = mem[::-1]
    if "--mid" in sys.argv: mem = mem[len(mem) // 2:] + mem[:len(mem) // 2]
    if "--midrev" in sys.argv: mem = mem[:len(mem) // 2][::-1] + mem[len(mem) // 2:][::-1]
    for m in mem:
        name = os.path.basename(m)[:-3]
        if os.path.exists(f"{OUT}/{name}.npz"): continue
        for a in range(3):
            try:
                with z.open(m) as s, open(tmp, "wb") as d: shutil.copyfileobj(s, d, 1 << 22)
                n = one(tmp, name); break
            except Exception as e: print(name, "attempt", a, type(e).__name__, e, flush=True); n = None; time.sleep(5)
            finally:
                if os.path.exists(tmp): os.remove(tmp)
        print(name, n, f"{time.time()-t0:.0f}s", flush=True)
print("DONE")
