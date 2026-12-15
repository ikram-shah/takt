# av_feats.py — decode one recording's MP3 audio / MP4 video (PyAV, runs in the main .venv) and compute cheap
# features per time window. Called by extract_probe.py. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# usage: av_feats.py <job.json>   job = {"audio": {name: path}, "video": {name: path}, "windows": [[t0, t1], ...],
#                                      "spans": {name: [first_ts, last_ts]}}   windows: {name: [[t0, t1], ...]} in seconds
#                                      relative to that stream's paired camera's first timestamp
import json, sys
import av, numpy as np

job = json.load(open(sys.argv[1])); out = {}

def audio_pcm(path):
    c = av.open(path); s = c.streams.audio[0]; xs = []
    for fr in c.decode(s):
        a = fr.to_ndarray().astype(np.float32)
        xs.append(a.mean(0) if a.ndim == 2 else a)
    sr = s.rate or s.codec_context.sample_rate; c.close()
    x = np.concatenate(xs) if xs else np.zeros(1, np.float32)
    if np.abs(x).max() > 2: x = x / 32768.0
    return x, sr

def a_feats(x, sr, t0, t1):
    i0, i1 = int(max(t0, 0) * sr), int(max(t1, 0) * sr)
    w = x[i0:i1]
    if len(w) < 64: return [np.nan] * 6
    rms = float(np.sqrt((w ** 2).mean())); peak = float(np.abs(w).max())
    spec = np.abs(np.fft.rfft(w[: min(len(w), 1 << 15)] * np.hanning(min(len(w), 1 << 15))))
    fr = np.fft.rfftfreq(min(len(w), 1 << 15), 1 / sr); cen = float((spec * fr).sum() / (spec.sum() + 1e-9))
    hop = max(1, sr // 50); env = np.sqrt(np.convolve(w ** 2, np.ones(hop) / hop, "valid")[::hop] + 1e-12)
    d = np.diff(np.log(env)) if len(env) > 2 else np.zeros(1)
    onsets = float((d > 1.0).sum()); hi = float((spec[fr > 2000] ** 2).sum() / ((spec ** 2).sum() + 1e-9))
    return [np.log(rms + 1e-9), np.log(peak + 1e-9), cen, onsets, hi, float(env.std() / (env.mean() + 1e-9))]

for name, path in job.get("audio", {}).items():
    try:
        x, sr = audio_pcm(path)
        # audio has no timestamps: assume it spans the paired camera's first..last timestamp (linear)
        span = job["spans"].get(name); scale = (len(x) / sr) / (span[1] - span[0]) if span else 1.0
        out[name] = [a_feats(x, sr, a * scale, b * scale) for a, b in job["windows"][name]]
    except Exception as e:
        out[name] = [[np.nan] * 6 for _ in job["windows"][name]]; out[name + "_error"] = str(e)

def motion(path):
    c = av.open(path); s = c.streams.video[0]; s.thread_type = "AUTO"; prev = None; e = []
    for fr in c.decode(s):
        g = fr.to_ndarray(format="gray", width=64, height=48).astype(np.float32)
        e.append(0.0 if prev is None else float(np.abs(g - prev).mean())); prev = g
    c.close(); return np.array(e)

for name, path in job.get("video", {}).items():
    try:
        e = motion(path); n = len(e); span = job["spans"][name]; fps = n / (span[1] - span[0])
        feats = []
        for a, b in job["windows"][name]:
            w = e[int(max(a, 0) * fps): int(max(b, 0) * fps)]
            feats.append([float(w.mean()), float(w.max()), float(w.std()), float((w < 0.5).mean())] if len(w) > 2 else [np.nan] * 4)
        out[name] = feats
    except Exception as e2:
        out[name] = [[np.nan] * 4 for _ in job["windows"][name]]; out[name + "_error"] = str(e2)

json.dump(out, open(sys.argv[1][:-5] + ".out.json", "w"), default=float)
