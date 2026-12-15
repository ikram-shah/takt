# hsr_place_eval.py — DESCRIPTIVE (not gated) evaluation on Thoduka, Gall, Plöger 2021 HSR placement data (Zenodo 4578539, CC BY 4.0).
# The release is session-confounded by construction: trials 0-47 (train) and 115-120 (validation) are all successes, trials 48-114
# (test) hold all 60 failures plus 7 successes. So: learn "normal" from the 54 successes outside the test block (good-only), score the
# test block, and report catch on the 60 failures AND false alarms on the 7 test-block successes (same session as the failures: the
# only check that the score responds to failure rather than session). Labels and anomaly frame ranges are never used as features.
# Signals: wrist F/T, arm joint efforts, head camera (frozen DINOv2 CLS) at fixed fractions of the trial (start, 50%, 75%, last frame).
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, glob
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "sim")]
import core
from sensors import trace_stats
X = "runs/system/raw/hsr_place/extract"; OUT = "runs/system/raw/hsr_place/feats.npz"
if not os.path.exists(OUT):
    import torch
    from PIL import Image
    from transformers import AutoImageProcessor, AutoModel
    torch.set_num_threads(2); proc = AutoImageProcessor.from_pretrained("facebook/dinov2-small"); net = AutoModel.from_pretrained("facebook/dinov2-small").eval()
    rows = []
    for s in ("train", "validation", "test"):
        for t in sorted(glob.glob(f"{X}/{s}/trial_*"), key=lambda p: int(p.split("_")[-1])):
            a = json.load(open(f"{t}/annotation.json")); W = np.load(f"{t}/wrench.npy"); E = np.load(f"{t}/joint_state_efforts.npy")
            names = [n.decode() for n in np.load(f"{t}/joint_names.npy")]; arm = [i for i, n in enumerate(names) if n.startswith(("arm_", "wrist_"))]
            fr = sorted(glob.glob(f"{t}/rgb/*.jpg")); pick = [fr[int(q * (len(fr) - 1))] for q in (0.0, 0.5, 0.75, 1.0)]
            with torch.no_grad(): emb = net(**proc(images=[Image.open(p).convert("RGB") for p in pick], return_tensors="pt")).last_hidden_state[:, 0].numpy()
            import data as D
            rows.append(dict(trial=int(t.split("_")[-1]), split=s, y=int(a["Outcomes"] != ["Success"]), outcomes="|".join(a["Outcomes"]),
                             ft=D._resample(W), eff=D._resample(E[:, arm]), emb=emb, n=len(W)))
            print(s, t.split("/")[-1], flush=True)
    np.savez_compressed(OUT, trial=np.array([r["trial"] for r in rows]), split=np.array([r["split"] for r in rows]), y=np.array([r["y"] for r in rows]),
                        outcomes=np.array([r["outcomes"] for r in rows]), ft=np.stack([r["ft"] for r in rows]), eff=np.stack([r["eff"] for r in rows]),
                        emb=np.stack([r["emb"] for r in rows]), n=np.array([r["n"] for r in rows]))
z = np.load(OUT); y = z["y"].astype(bool); test = z["split"] == "test"; ref = ~test
assert not y[ref].any(), "reference set must be successes only"
nrm = lambda a: a / np.linalg.norm(a, axis=-1, keepdims=True); e = z["emb"]
B = dict(ft=trace_stats(z["ft"]), eff=trace_stats(z["eff"]), dur=z["n"][:, None].astype(np.float32),
         cam_last=e[:, 3], cam_change=np.column_stack([e[:, 3] - e[:, 0], (nrm(e[:, 3]) * nrm(e[:, 0])).sum(1), (nrm(e[:, 3]) * nrm(e[:, 2])).sum(1)]))
def zscore_novelty(Xr, Xt, k=5):
    mu, sd = Xr.mean(0), Xr.std(0) + 1e-6; Z = np.abs((Xt - mu) / sd); return np.sort(Z, 1)[:, -k:].mean(1)
def loo_ref(Xr, k=5):   # leave-one-out novelty of the reference successes (to set the cut without seeing the test block)
    return np.array([zscore_novelty(np.delete(Xr, i, 0), Xr[i:i + 1], k)[0] for i in range(len(Xr))])
res = {}
for name, blocks in (("F/T + joints (robot sensors)", ["ft", "eff", "dur"]), ("head camera after the step", ["cam_last", "cam_change"]),
                     ("robot sensors + head camera", ["ft", "eff", "dur", "cam_last", "cam_change"])):
    Xa = np.hstack([B[b] for b in blocks]).astype(np.float64)
    if "cam_last" in blocks:                                    # PCA fitted on the reference successes only
        from sklearn.decomposition import PCA
        ci = sum(B[b].shape[1] for b in blocks if b in ("ft", "eff", "dur")); P = PCA(10, random_state=0).fit(Xa[ref][:, ci:ci + 384])
        Xa = np.hstack([Xa[:, :ci], P.transform(Xa[:, ci:ci + 384]), Xa[:, ci + 384:]])
    st = zscore_novelty(Xa[ref], Xa[test]); sr = np.sort(loo_ref(Xa[ref])); yt = y[test]; out = {}
    for k, t in core.TS.items():
        f = st > sr[core.k_conf(len(sr), t) - 1]
        out[k] = dict(caught=int(f[yt].sum()), n_fail=int(yt.sum()), catch_ci=core.wilson(int(f[yt].sum()), int(yt.sum())),
                      flagged_test_block_ok=int(f[~yt].sum()), n_test_block_ok=int((~yt).sum()),
                      by_outcome={o: [int(f[yt & (np.char.find(z["outcomes"][test].astype(str), o) >= 0)].sum()), int((yt & (np.char.find(z["outcomes"][test].astype(str), o) >= 0)).sum())]
                                  for o in ("Object falls to the ground", "Another object is significantly disturbed", "Object does not reach intended position", "Robot is disturbed", "Camera occluded")})
    out["auc_test_block"] = core.auc(yt, st); res[name] = out
    print(name, {k: (v["caught"], v["n_fail"], v["flagged_test_block_ok"], v["n_test_block_ok"]) for k, v in out.items() if k != "auc_test_block"}, "AUC", out["auc_test_block"], flush=True)
res["_note"] = ("DESCRIPTIVE, not gated: all failures sit in one contiguous collection block (trials 48-114); the cut is set from leave-one-out novelty of "
                "54 successes outside that block (with 54 references the '1% point' is the maximum). The 7 successes inside the block are the only "
                "same-session false-alarm check, so false alarms cannot be resolved to 1%.")
os.makedirs("experiments/system/reports/hsr_place", exist_ok=True); json.dump(res, open("experiments/system/reports/hsr_place/eval.json", "w"), indent=1)

# ---- depth-change check (added 2026-12-08 after the embedding result): the head camera's DEPTH between the 75% frame and the last frame.
# A falling or disturbed object changes depth over an area; label-free stats: fraction of pixels changing > 3 / 10 cm, overall and per
# image quadrant, and the mean absolute change. Cached to runs/system/raw/hsr_place/depth.npz.
DP = "runs/system/raw/hsr_place/depth.npz"
if not os.path.exists(DP):
    F = []
    for s, tr in zip(z["split"], z["trial"]):
        fr = sorted(glob.glob(f"{X}/{s}/trial_{int(tr):03d}/depth/*.npy")); a, b = np.load(fr[int(0.75 * (len(fr) - 1))]).astype(np.float32), np.load(fr[-1]).astype(np.float32)
        sc = 0.001 if np.nanmax(b) > 50 else 1.0; a, b = a * sc, b * sc; v = (a > 0) & (b > 0) & np.isfinite(a) & np.isfinite(b); d = np.where(v, np.abs(b - a), 0.0)
        H, W = d.shape; q = [d[:H // 2, :W // 2], d[:H // 2, W // 2:], d[H // 2:, :W // 2], d[H // 2:, W // 2:]]
        F.append([float((d > 0.03).mean()), float((d > 0.10).mean()), float(d[v].mean()) if v.any() else 0.0] + [float((x > 0.03).mean()) for x in q] + [float((x > 0.10).mean()) for x in q])
    np.savez(DP, f=np.array(F, np.float32))
Dd = np.load(DP)["f"]; st = zscore_novelty(Dd[ref], Dd[test], k=3); sr = np.sort(loo_ref(Dd[ref], k=3)); yt = y[test]; out = {}
oc = z["outcomes"][test].astype(str)
for k, t in core.TS.items():
    f = st > sr[core.k_conf(len(sr), t) - 1]
    out[k] = dict(caught=int(f[yt].sum()), n_fail=int(yt.sum()), catch_ci=core.wilson(int(f[yt].sum()), int(yt.sum())), flagged_test_block_ok=int(f[~yt].sum()), n_test_block_ok=int((~yt).sum()),
                  by_outcome={o: [int(f[yt & (np.char.find(oc, o) >= 0)].sum()), int((yt & (np.char.find(oc, o) >= 0)).sum())] for o in ("Object falls to the ground", "Another object is significantly disturbed", "Object does not reach intended position", "Robot is disturbed", "Camera occluded")})
out["auc_test_block"] = core.auc(yt, st); res["head-camera depth change after the step"] = out
print("depth change", {k: (v["caught"], v["n_fail"], v["flagged_test_block_ok"], v["n_test_block_ok"]) for k, v in out.items() if k != "auc_test_block"}, "AUC", out["auc_test_block"], out["5%"]["by_outcome"], flush=True)
json.dump(res, open("experiments/system/reports/hsr_place/eval.json", "w"), indent=1)
