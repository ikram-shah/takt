# droid_vlm.py <lab> [...] — second opinion from a small open-weight VLM (SmolVLM2-500M-Video-Instruct, Apache-2.0, local on the M1 GPU)
# for DROID episodes that the best checker (R19) sends to a person (its unsure band; non-sealed episodes only). For each episode: fetch the
# LAST frame of the exterior-1 and wrist cameras again, ask "Did the robot complete its task successfully? Answer yes or no.", keep
# P(yes) per camera. Videos are deleted after use. Output runs/system/cache/droidvlm_<lab>.npz (dict rowid -> [p_ext1, p_wrist], nan if missing),
# checkpointed every 32 episodes. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, tempfile, urllib.request, concurrent.futures as cf
import numpy as np, cv2, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from transformers import AutoProcessor, AutoModelForImageTextToText
from PIL import Image
MID = "HuggingFaceTB/SmolVLM2-500M-Video-Instruct"; DEV = "mps" if torch.backends.mps.is_available() else "cpu"
proc = AutoProcessor.from_pretrained(MID); vlm = AutoModelForImageTextToText.from_pretrained(MID, torch_dtype=torch.float16 if DEV == "mps" else torch.float32).to(DEV).eval()
Q = "This is the last camera frame of a robot manipulation episode. Did the robot complete its task successfully? Answer yes or no."
PROMPT = proc.apply_chat_template([{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": Q}]}], add_generation_prompt=True)
YES = proc.tokenizer(" yes", add_special_tokens=False).input_ids[-1]; NO = proc.tokenizer(" no", add_special_tokens=False).input_ids[-1]
GS = "https://storage.googleapis.com/gresearch/"; UA = {"User-Agent": "research-client"}
def get(u):
    for k in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
        except Exception: pass
    return None
def last_frame(mp4):
    with tempfile.NamedTemporaryFile(suffix=".mp4") as f:
        f.write(mp4); f.flush(); cap = cv2.VideoCapture(f.name); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        for j in range(0, 30):
            cap.set(cv2.CAP_PROP_POS_FRAMES, max(n - 1 - j, 0)); ok, fr = cap.read()
            if ok: cap.release(); return Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
        cap.release(); return None
def fetch(meta_path):
    m = get(GS + meta_path)
    if m is None: return [None, None]
    m = json.loads(m); d = os.path.dirname(meta_path); out = []
    for s in (m.get("ext1_cam_serial"), m.get("wrist_cam_serial")):
        v = get(f"{GS}{d}/recordings/MP4/{s}.mp4") if s else None
        out.append(last_frame(v) if v else None)
    return out
def p_yes(img):
    if img is None: return float("nan")
    inp = proc(text=PROMPT, images=[img], return_tensors="pt").to(DEV)
    with torch.no_grad(): lo = vlm(**inp).logits[0, -1].float()
    return float(torch.softmax(lo[[YES, NO]], 0)[0])
if __name__ == "__main__":
    band = json.load(open("runs/system/cache/r19_band_rowids.json"))
    for lab in sys.argv[1:]:
        out = f"runs/system/cache/droidvlm_{lab}.npz"; have = dict(np.load(out, allow_pickle=True)["d"].item()) if os.path.exists(out) else {}
        todo = [r for r in band[lab] if r not in have]; print(lab, len(band[lab]), "band episodes,", len(todo), "to do", flush=True)
        for s in range(0, len(todo), 32):
            chunk = todo[s:s + 32]
            with cf.ThreadPoolExecutor(6) as ex: imgs = list(ex.map(fetch, chunk))
            for r, (e, w) in zip(chunk, imgs): have[r] = [p_yes(e), p_yes(w)]
            np.savez(out, d=np.array(have, dtype=object)); print(lab, len(have), "/", len(band[lab]), flush=True)
        print(lab, "DONE", flush=True)
