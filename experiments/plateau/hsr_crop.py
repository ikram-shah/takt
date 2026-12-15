# hsr_crop.py — HSR head camera, drop-focused crop (Toyota HSR only; Kinova never decoded). After release, find where the image changes most
# between release and +0.5 s / +1 s (motion of a falling or held object), crop 160x160 around it at +0.5, +1, +2 s, embed with frozen
# DINOv2-small; also keep motion-energy stats of the lower half of the frame. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import io, os, tarfile, tempfile, numpy as np, requests, cv2, torch
from transformers import AutoImageProcessor, AutoModel
torch.set_num_threads(1)
robot = {}
for s in ("train", "val", "test"):
    z = np.load(f"runs/g4/handover/{s}.npz"); robot.update({(s, n): r for n, r in zip(z["names"], z["robot"])})
proc = AutoImageProcessor.from_pretrained("facebook/dinov2-small"); net = AutoModel.from_pretrained("facebook/dinov2-small").eval()
ZB = "https://zenodo.org/records/10708763/files/"; OUT = "runs/g4/hsr_crop"; os.makedirs(OUT, exist_ok=True)
def process(mp4, act):
    L = len(act); rel = int(np.argmax(act >= 3)) if (act >= 3).any() else L - 1
    with tempfile.NamedTemporaryFile(suffix=".mp4", dir=OUT) as tf:
        tf.write(mp4); tf.flush(); cap = cv2.VideoCapture(tf.name); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); fps = cap.get(cv2.CAP_PROP_FPS) or 30; k = n / L
        def get(i):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(np.clip(i, 0, n - 1))); ok, fr = cap.read(); return cv2.cvtColor(fr, cv2.COLOR_BGR2RGB) if ok else None
        r0 = rel * k; fr = [get(r0 + d * fps) for d in (0, 0.5, 1.0, 2.0)]; cap.release()
    if any(f is None for f in fr): return np.zeros(3 * 384 + 6, np.float32)
    g = [cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).astype(np.float32), (21, 21), 0) for f in fr]
    diff = np.abs(g[1] - g[0]) + np.abs(g[2] - g[1]); y, x = np.unravel_index(np.argmax(diff), diff.shape); H, W = diff.shape; h = 80
    y0, x0 = int(np.clip(y - h, 0, H - 2 * h)), int(np.clip(x - h, 0, W - 2 * h))
    crops = [f[y0:y0 + 2 * h, x0:x0 + 2 * h] for f in fr[1:]]
    with torch.no_grad(): e = net(**proc(images=crops, return_tensors="pt")).last_hidden_state[:, 0].numpy().reshape(-1)
    lower = [float(np.abs(g[i + 1] - g[i])[H // 2:].mean()) for i in range(3)]; motion = [float(diff.mean()), float(diff.max()), float(y / H)]
    return np.concatenate([e, lower, motion]).astype(np.float32)
for split, fn in (("test", "test_set.tar.gz"), ("val", "val_set.tar.gz"), ("train", "training_set.tar.gz")):
    if os.path.exists(f"{OUT}/{split}.npz"): continue
    cur, E = {}, {}
    with requests.get(ZB + fn + "?download=1", stream=True, timeout=600) as r:
        r.raise_for_status(); r.raw.decode_content = True
        with tarfile.open(fileobj=r.raw, mode="r|gz") as tf:
            for m in tf:
                b = os.path.basename(m.name); tr = os.path.basename(os.path.dirname(m.name))
                if not m.isfile() or robot.get((split, tr)) != "Toyota HSR" or b not in ("head_cam.mp4", "robot_actions.npy"): continue
                cur.setdefault(tr, {})[b] = tf.extractfile(m).read(); d = cur[tr]
                if len(d) == 2: E[tr] = process(d["head_cam.mp4"], np.load(io.BytesIO(d["robot_actions.npy"]))); del cur[tr]
    np.savez(f"{OUT}/{split}.npz", names=np.array(list(E)), feat=np.stack(list(E.values()))); print(split, "HSR crops", len(E), flush=True)
print("DONE")
