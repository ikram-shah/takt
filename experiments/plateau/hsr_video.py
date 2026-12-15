# hsr_video.py — Toyota HSR only (Kinova is never decoded): head-camera frames after release -> frozen DINOv2-small embeddings.
# Release = first frame of the robot's own "retract" phase (robot_actions >= 3). Keeps 5 frames: release, +0.5 s, +1 s, +2 s, last.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import io, os, json, tarfile, tempfile, numpy as np, requests, cv2, torch
from transformers import AutoImageProcessor, AutoModel
torch.set_num_threads(3)
robot = {}
for s in ("train", "val", "test"):
    z = np.load(f"runs/g4/handover/{s}.npz"); robot.update({(s, n): r for n, r in zip(z["names"], z["robot"])})
proc = AutoImageProcessor.from_pretrained("facebook/dinov2-small"); net = AutoModel.from_pretrained("facebook/dinov2-small").eval()
ZB = "https://zenodo.org/records/10708763/files/"; OUT = "runs/g4/hsr_video"; os.makedirs(OUT, exist_ok=True)
def frames_at(mp4_bytes, idx):
    with tempfile.NamedTemporaryFile(suffix=".mp4", dir=OUT) as tf:
        tf.write(mp4_bytes); tf.flush(); cap = cv2.VideoCapture(tf.name); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); fps = cap.get(cv2.CAP_PROP_FPS) or 30; out = []
        for i in idx(n, fps):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(np.clip(i, 0, n - 1))); ok, fr = cap.read(); out.append(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB) if ok else np.zeros((224, 224, 3), np.uint8))
        cap.release(); return out
for split, fn in (("test", "test_set.tar.gz"), ("val", "val_set.tar.gz"), ("train", "training_set.tar.gz")):
    if os.path.exists(f"{OUT}/{split}.npz"): continue
    cur, E = {}, {}
    with requests.get(ZB + fn + "?download=1", stream=True, timeout=600) as r:
        r.raise_for_status(); r.raw.decode_content = True
        with tarfile.open(fileobj=r.raw, mode="r|gz") as tf:
            for m in tf:
                b = os.path.basename(m.name); tr = os.path.basename(os.path.dirname(m.name))
                if not m.isfile() or robot.get((split, tr)) != "Toyota HSR" or b not in ("head_cam.mp4", "robot_actions.npy"): continue
                cur.setdefault(tr, {})[b] = tf.extractfile(m).read()
                d = cur[tr]
                if "head_cam.mp4" in d and "robot_actions.npy" in d:
                    act = np.load(io.BytesIO(d["robot_actions.npy"])); L = len(act); rel = int(np.argmax(act >= 3)) if (act >= 3).any() else L - 1
                    def idx(n, fps, rel=rel, L=L):
                        k = n / L; return [rel * k, rel * k + 0.5 * fps, rel * k + fps, rel * k + 2 * fps, n - 1]
                    fr = frames_at(d["head_cam.mp4"], idx)
                    with torch.no_grad(): e = net(**proc(images=fr, return_tensors="pt")).last_hidden_state[:, 0].numpy()
                    E[tr] = e.astype(np.float32); del cur[tr]
    np.savez(f"{OUT}/{split}.npz", names=np.array(list(E)), emb=np.stack(list(E.values()))); print(split, "HSR trials embedded", len(E), flush=True)
print("DONE")
