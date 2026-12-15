# droid_cam_embed.py <lab> [...] — DROID camera streams as a task-aware signal (precision push, 2026-12-11).
# For every NON-SEALED episode of a lab (rows of runs/system/cache/droid_<lab>.npz; sealed episodes are never fetched), download the three
# mono MP4s (wrist + two exterior cameras; roles from the episode's metadata JSON), take the first and last frame of each, embed them with a
# frozen DINOv2-small (local, CPU), delete the videos. Output runs/system/cache/droidcam_<lab>.npz: rowid, emb (n, 3 cams, 2 frames, 384),
# ok flags. Checkpointed every 50 episodes (resumes). DROID raw 1.0.1 from the public bucket gs://gresearch/robotics/droid_raw (licence:
# unconfirmed at source, see evidence/REAL_DATA.md). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, glob, tempfile, urllib.request, concurrent.futures as cf
import numpy as np, cv2, torch
from transformers import AutoImageProcessor, AutoModel
torch.set_num_threads(3); proc = AutoImageProcessor.from_pretrained("facebook/dinov2-small"); net = AutoModel.from_pretrained("facebook/dinov2-small").eval()
GS = "https://storage.googleapis.com/gresearch/"; UA = {"User-Agent": "research-client"}
def get(u, timeout=120):
    for k in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout).read()
        except Exception: pass
    return None
def frames(mp4):
    with tempfile.NamedTemporaryFile(suffix=".mp4") as f:
        f.write(mp4); f.flush(); cap = cv2.VideoCapture(f.name); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); out = []
        for i in (0, max(n - 1, 0)):
            cap.set(cv2.CAP_PROP_POS_FRAMES, i); ok, fr = cap.read()
            if not ok and i > 0:                                   # some files under-report the frame count: step back
                for j in range(1, 30):
                    cap.set(cv2.CAP_PROP_POS_FRAMES, max(i - j, 0)); ok, fr = cap.read()
                    if ok: break
            out.append(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB) if ok else None)
        cap.release(); return out
def fetch_episode(meta_path):
    d = os.path.dirname(meta_path); m = get(GS + meta_path)
    if m is None: return None
    m = json.loads(m); ser = [m.get("wrist_cam_serial"), m.get("ext1_cam_serial"), m.get("ext2_cam_serial")]
    imgs = []
    for s in ser:
        v = get(f"{GS}{d}/recordings/MP4/{s}.mp4") if s else None
        imgs += frames(v) if v else [None, None]
    return imgs
for lab in sys.argv[1:]:
    out = f"runs/system/cache/droidcam_{lab}.npz"; z = np.load(f"runs/system/cache/droid_{lab}.npz"); rid = [str(r) for r in z["rowid"]]
    have = dict(np.load(out, allow_pickle=True)["d"].item()) if os.path.exists(out) else {}
    todo = [r for r in rid if r not in have]; print(lab, len(rid), "episodes,", len(todo), "to do", flush=True)
    for s in range(0, len(todo), 48):
        chunk = todo[s:s + 48]
        with cf.ThreadPoolExecutor(6) as ex: got = list(ex.map(fetch_episode, chunk))
        for r, imgs in zip(chunk, got):
            if imgs is None: have[r] = (np.zeros((3, 2, 384), np.float32), False); continue
            okm = [im is not None for im in imgs]; E = np.zeros((6, 384), np.float32)
            if any(okm):
                with torch.no_grad(): e = net(**proc(images=[im for im in imgs if im is not None], return_tensors="pt")).last_hidden_state[:, 0].numpy()
                E[np.where(okm)[0]] = e
            have[r] = (E.reshape(3, 2, 384), all(okm))
        np.savez(out, d=np.array(have, dtype=object)); print(lab, len(have), "/", len(rid), flush=True)
    print(lab, "DONE", flush=True)
