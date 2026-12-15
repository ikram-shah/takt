# extract_probe.py — stream REASSEMBLE DEV recordings one at a time and keep cheap per-segment features of the
# modalities the r2 checker does not use. Raw .h5 is deleted right after. Resumable (one .npz per recording).
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
#
# usage (from the repo root): runs/venv-g4/bin/python experiments/probes/extract_probe.py <names.txt>
# Exam safety: refuses any recording in the official test sessions; features only for dev segments (part not one of
# the 4 exam parts). Families (each computed on 4 windows: whole, first 25%, last 20%, 1 s after the segment):
#   ft_fine  full-rate force/torque: level, high-frequency residual, peak rate, spikes
#   grip     gripper effort / velocity / position (effort and velocity are not in r2)
#   pose     Cartesian pose height change, path, end speed; compensated base force/torque
#   audio    hand + scene (hama1) microphones (MP3): log RMS, log peak, centroid, onsets, high band, envelope var
#   video    wrist camera motion energy (frame differences at 64x48)
import os, sys, json, time, shutil, subprocess, zipfile
import numpy as np, h5py
from remotezip import RemoteZip

URL = "https://researchdata.tuwien.ac.at/records/0ewrv-8cb44/files/data.zip?download=1"
OUT = "runs/probes/feat"; TMP = "runs/probes/tmp"; os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)
MAINPY = ".venv/bin/python"
TEST_SESSIONS = {x.strip().removesuffix(".h5") for x in
                 zipfile.ZipFile("runs/g4/splits.zip").read("test_split1.txt").decode().splitlines() if x.strip()}
TEST_PARTS = {"medium gear", "round peg 3", "small gear", "square peg 4"}
sys.path.insert(0, os.path.dirname(__file__))
from probe_lib_meta import parse, as_str, as_scalar, align_units   # light helpers (no data load)

def win(a, b):
    L = b - a
    return [(a, b), (a, a + 0.25 * L), (b - 0.2 * L, b), (b, b + 1.0)]

def sl(ts, x, a, b):
    i0, i1 = np.searchsorted(ts, a), np.searchsorted(ts, b); return x[i0:i1]

def ft_feats(F, T):
    if len(F) < 20: return [np.nan] * 6
    Fn, Tn = np.linalg.norm(F, axis=1), np.linalg.norm(T, axis=1)
    k = 50; dF = np.diff(Fn)
    rf = Fn[k:] - np.convolve(Fn, np.ones(k) / k, "valid")[:-1] if len(Fn) > k + 1 else Fn - Fn.mean()
    rt = Tn[k:] - np.convolve(Tn, np.ones(k) / k, "valid")[:-1] if len(Tn) > k + 1 else Tn - Tn.mean()
    mad = np.median(np.abs(dF - np.median(dF))) + 1e-9
    return [Fn.mean(), dF.std(), np.abs(dF).max(), np.sqrt((rf ** 2).mean()), float((np.abs(dF) > 8 * mad).sum()), np.sqrt((rt ** 2).mean())]

def grip_feats(E, V, P):
    if len(E) < 5: return [np.nan] * 5
    e = E.sum(1); p = P.sum(1)
    return [e.mean(), e[-max(1, len(e) // 10):].mean(), np.abs(e).max(), np.abs(V).max(), p[-1] - p[0]]

def pose_feats(Pz, Pxyz, V, BF, BT):
    if len(Pz) < 5: return [np.nan] * 6
    path = np.linalg.norm(np.diff(Pxyz, axis=0), axis=1).sum()
    sp = np.linalg.norm(V[:, :3], axis=1) if len(V) else np.array([np.nan])
    bf = np.linalg.norm(BF, axis=1).mean() if len(BF) else np.nan; bt = np.linalg.norm(BT, axis=1).mean() if len(BT) else np.nan
    return [Pz[-1] - Pz[0], Pz.min() - Pz[0], path, sp[-max(1, len(sp) // 10):].mean(), bf, bt]

def one(name):
    assert name not in TEST_SESSIONS, f"{name} is an exam session"
    h5 = f"{TMP}/{name}.h5"
    if not os.path.exists(h5):
        with RemoteZip(URL) as z, z.open(f"data/{name}.h5") as src, open(h5 + ".part", "wb") as dst:
            shutil.copyfileobj(src, dst, 1 << 22)
        os.rename(h5 + ".part", h5)
    ids, fams = [], {k: [] for k in ("ft_fine", "grip", "pose")}
    job = {"audio": {}, "video": {}, "windows": {}, "spans": {}}
    with h5py.File(h5, "r") as f:
        rs, T = f["robot_state"], f["timestamps"]
        g = lambda k: (np.asarray(T[k][()], float).reshape(-1), np.asarray(rs[k][()], float))
        tF, F = g("measured_force"); _, Tq = g("measured_torque")
        tG, GE = g("gripper_efforts"); _, GV = g("gripper_velocities"); _, GP = g("gripper_positions")
        tP, P = g("pose"); tV, V = g("velocity"); tB, BF = g("compensated_base_force"); _, BT = g("compensated_base_torque")
        for k, (src, cam) in {"hand_audio": ("hand_audio", "hand"), "hama1_audio": ("hama1_audio", "hama1"), "hand_video": ("hand", "hand")}.items():
            if src not in f or cam not in T: continue
            path = f"{TMP}/{name}_{k}.{'mp3' if 'audio' in k else 'mp4'}"
            data = f[src][()]
            open(path, "wb").write(data.astype(np.uint8).tobytes() if "audio" in k else data.tobytes())
            (job["audio"] if "audio" in k else job["video"])[k] = path
            ts = np.asarray(T[cam][()], float); job["spans"][k] = [float(ts[0]), float(ts[-1])]; job["windows"][k] = []
        seg = f["segments_info"]
        for s in sorted(seg.keys(), key=lambda s: (len(s), s)):
            x = seg[s]
            if not isinstance(x, h5py.Group) or not all(q in x for q in ("start", "end", "success")): continue
            verb, obj = parse(as_str(x["text"]) if "text" in x else "")
            if obj in TEST_PARTS: continue                       # cross-term rows: neither dev nor exam, not needed
            a, b = align_units(as_scalar(x["start"]), tF), align_units(as_scalar(x["end"]), tF)
            if a is None or b is None or b <= a: continue
            ids.append(f"{name}/{s}"); W = win(a, b)
            fams["ft_fine"].append(sum((ft_feats(sl(tF, F, *w), sl(tF, Tq, *w)) for w in W), []))
            fams["grip"].append(sum((grip_feats(sl(tG, GE, *w), sl(tG, GV, *w), sl(tG, GP, *w)) for w in W), []))
            fams["pose"].append(sum((pose_feats(sl(tP, P[:, 2], *w), sl(tP, P[:, :3], *w), sl(tV, V, *w), sl(tB, BF, *w), sl(tB, BT, *w)) for w in W), []))
            for k in job["windows"]:
                o = job["spans"][k][0]; job["windows"][k] += [[w[0] - o, w[1] - o] for w in W]
    os.remove(h5)                                                    # raw recording is never kept
    jp = f"{TMP}/{name}_job.json"; json.dump(job, open(jp, "w"))
    r = subprocess.run([MAINPY, os.path.join(os.path.dirname(__file__), "av_feats.py"), jp], capture_output=True, text=True,
                       env={**os.environ, "OMP_NUM_THREADS": "3"})
    av = json.load(open(jp[:-5] + ".out.json")) if r.returncode == 0 else {}
    for k in ("hand_audio", "hama1_audio", "hand_video"):
        n = 6 if "audio" in k else 4
        rows = av.get(k, [[np.nan] * n] * (4 * len(ids)))
        fams[k] = [sum(rows[4 * i: 4 * i + 4], []) for i in range(len(ids))]
    for p in list(job["audio"].values()) + list(job["video"].values()) + [jp, jp[:-5] + ".out.json"]:
        if os.path.exists(p): os.remove(p)
    np.savez_compressed(f"{OUT}/{name}.npz", ids=np.array(ids), **{k: np.array(v, np.float32) for k, v in fams.items()},
                        av_errors=np.array([str({k: v for k, v in av.items() if k.endswith("_error")}), r.stderr[-300:]]))
    return len(ids)

if __name__ == "__main__":
    names = [l.strip() for l in open(sys.argv[1]) if l.strip()]
    for nm in names:
        if os.path.exists(f"{OUT}/{nm}.npz"): continue
        t0 = time.time()
        for attempt in range(3):
            try:
                n = one(nm); break
            except Exception as e:
                print(f"{nm}: attempt {attempt + 1} failed: {type(e).__name__}: {e}", flush=True); n = None; time.sleep(5)
        print(f"{nm}: {n} dev segments, {time.time() - t0:.0f}s, free {shutil.disk_usage('/').free / 1e9:.0f} GB", flush=True)
    print("DONE", flush=True)
