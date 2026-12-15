# precision_push.py scores|rules — fewer hand-offs at the same let-through, on NON-SEALED data only (2026-12-11).
# Sealed splits are never read (data.load() returns the working cache: search + validation; it asserts no sealed group is present).
# scores: nested grouped CV per dataset and config. Outer GroupKFold(5) by the dataset's leak unit (recording / trial / scene); inside each
#         outer training part an inner GroupKFold(5) gives out-of-fold training scores. Saved to runs/system/precision_push/<ds>__<cfg>.npz
#         (checkpoint: an existing file is skipped).
# rules:  every threshold is picked from the INNER (training-fold) scores only, then applied to the outer test fold. Pooled over folds.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, time
for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"): os.environ.setdefault(v, "2")
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data
from sklearn.model_selection import GroupKFold
CK = "runs/system/precision_push"; os.makedirs(CK, exist_ok=True)
DS = ["hsr", "reassemble", "droid:CLVR", "droid:RAIL", "droid:RPL", "droid:TRI", "droid:IRIS", "droid:PennPAL"]
CFG = {   # name -> (features, model); 'inc' = today's incumbent / baseline recipe
    "hsr": {"inc": (["ftj"], "logreg"), "q_gbm": (["quarters"], "gbm"), "ftj_crop_lr": (["ftj", "crop"], "logreg"), "q_crop_bag": (["quarters", "crop"], "bag5")},
    "reassemble": {"inc": (["stat", "post"], "gbm"), "rich_chr_gbm": (["stat", "rich", "post", "chronos"], "gbm"), "rich_bag": (["stat", "rich", "post"], "bag5"),
                   "rich_chr_lr": (["stat", "rich", "post", "chronos"], "logreg")},
    "droid": {"inc": None, "bag5": (["x"], "bag5"), "lr": (["x"], "logreg"), "gbm_deep": (["x"], "gbm_deep")},
}
INC_DROID = {"droid:CLVR": "bag5", "droid:RAIL": "bag5", "droid:TRI": "bag5", "droid:RPL": "lr", "droid:IRIS": "bag5", "droid:PennPAL": "bag5"}
def cfgs(ds):
    k = ds.split(":")[0]; c = dict(CFG[k])
    if k == "droid": c.pop("inc")
    return c
def nested(X, y, g, model):
    out = np.zeros(len(y)); fold = np.zeros(len(y), int); inner = {}
    for i, (a, b) in enumerate(GroupKFold(5).split(X, y, g)):
        s_in, _ = core.oof(X[a], y[a], g[a], model); inner[i] = (a, s_in)
        out[b] = core.model(model).fit(X[a], y[a]).score(X[b]); fold[b] = i
    return out, fold, inner
def scores():
    for ds in DS:
        d = data.load(ds); y = d["y"].astype(int); g = d["group"]
        for name, (feats, model) in cfgs(ds).items():
            p = f"{CK}/{ds.replace(':', '_')}__{name}.npz"
            if os.path.exists(p): continue
            t0 = time.time(); X = np.nan_to_num(np.hstack([d["blocks"][f] for f in feats]).astype(np.float32))
            s, fold, inner = nested(X, y, g, model)
            np.savez_compressed(p, score=s, fold=fold, y=y, **{f"in{i}_rows": inner[i][0] for i in inner}, **{f"in{i}_score": inner[i][1] for i in inner})
            print("scores", ds, name, feats, model, "AUC", core.auc(y, s), f"{time.time() - t0:.0f}s", flush=True)

# ----------------------------------------------------------------------------------------------------------------- rules
def load(ds, name):
    z = np.load(f"{CK}/{ds.replace(':', '_')}__{name}.npz"); return z
def rank_avg(zs):   # ensemble: average of within-fold percentile ranks (outer test vs inner reference of the same fold), per fold
    base = zs[0]; y = base["y"]; fold = base["fold"]; out = np.zeros(len(y)); inner = {}
    for i in range(5):
        a = base[f"in{i}_rows"]; b = fold == i
        ref = [np.sort(z[f"in{i}_score"]) for z in zs]
        out[b] = np.mean([np.searchsorted(r, z["score"][b], side="right") / len(r) for r, z in zip(ref, zs)], 0)
        inner[i] = (a, np.mean([np.searchsorted(r, z[f"in{i}_score"], side="right") / len(r) for r, z in zip(ref, zs)], 0))
    return dict(score=out, fold=fold, y=y, inner=inner)
def as_dict(z): return dict(score=z["score"], fold=z["fold"], y=z["y"], inner={i: (z[f"in{i}_rows"], z[f"in{i}_score"]) for i in range(5)})
def crc_pass(f_scores, alpha):
    """conformal risk control on failures: commit if score <= t; the k-th smallest training failure score with k = floor((n+1)*alpha).
    If k == 0 nothing is committed. Guarantees E[let-through rate among failures] <= alpha (exchangeability)."""
    s = np.sort(f_scores); k = int(np.floor((len(s) + 1) * alpha))
    return -np.inf if k < 1 else s[k - 1] - 1e-12
def frozen_rule(si, yi):
    t_fail = core.cut_at(si[~yi], core.TS["1%"]); best = -np.inf
    for q in (0.0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3):
        tp = min(float(np.quantile(si[yi], q)), t_fail) if q > 0 else -np.inf
        if (si[yi] <= tp).mean() <= 0.02: best = tp
    return best, t_fail
def precision_fail(si, yi, prec):
    """lowest reject threshold whose training rejections keep precision >= prec (and at least the 1% conformal cut as a ceiling)"""
    order = np.argsort(-si); ys = yi[order]; tp = np.cumsum(ys); n = np.arange(1, len(ys) + 1); ok = np.where(tp / n >= prec)[0]
    cap = core.cut_at(si[~yi], core.TS["1%"])
    return cap if not len(ok) else min(cap, float(si[order][ok[-1]]) - 1e-12)
def apply(D, rule, **kw):
    """D: dict(score, fold, y, inner). Returns per-row decisions: 1 commit, -1 reject, 0 person."""
    dec = np.zeros(len(D["y"]), int); s, y, fold = D["score"], D["y"].astype(bool), D["fold"]
    for i in range(5):
        a, si = D["inner"][i]; yi = y[a]; b = fold == i
        if rule == "frozen": tp, tf = frozen_rule(si, yi)
        elif rule == "crc": tp = crc_pass(si[yi], kw["alpha"]); tf = core.cut_at(si[~yi], kw.get("beta", core.TS["1%"])) if kw.get("prec") is None else precision_fail(si, yi, kw["prec"])
        tp = min(tp, tf); dec[b & (s <= tp)] = 1; dec[b & (s > tf)] = -1
    return dec
def tally(dec, y):
    y = y.astype(bool); N = len(y); F = int(y.sum()); G = N - F; lt = int(((dec == 1) & y).sum()); per = int((dec == 0).sum()); gc = int(((dec == 1) & ~y).sum())
    rej = int((dec == -1).sum()); rtp = int(((dec == -1) & y).sum())
    return dict(steps=N, failures=F, good=G, let_through=[lt, F, core.wilson(lt, F)], to_person=[per, N, core.wilson(per, N)], good_committed=[gc, G, core.wilson(gc, G)],
                rejected=[rej, N], reject_precision=[rtp, rej, core.wilson(rtp, rej)], goods_rejected=[rej - rtp, G])
def pooled(parts):
    dec = np.concatenate([p[0] for p in parts]); y = np.concatenate([p[1] for p in parts]); return tally(dec, y)

if __name__ == "__main__":
    if sys.argv[1] == "scores": os.nice(10); scores(); print("SCORES DONE", flush=True)

# ======================================================================= round 2 (2026-12-11): temporal context + DROID cameras
from sklearn.base import BaseEstimator
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
class CamHead(BaseEstimator):
    """light head over [proprio | camera embedding]: PCA(k) on the camera part fitted on TRAINING rows only, then a model on
    [proprio, camera PCs]. n_prop = number of proprio columns at the front."""
    def __init__(self, n_prop=95, k=32, head="logreg"): self.n_prop, self.k, self.head = n_prop, k, head
    def fit(self, X, y):
        C = X[:, self.n_prop:]; self.sc = StandardScaler().fit(C); self.p = PCA(min(self.k, C.shape[1], len(y) - 1), random_state=0).fit(self.sc.transform(C))
        self.m = core.model(self.head).fit(self._z(X), y); return self
    def _z(self, X): return np.hstack([X[:, :self.n_prop], self.p.transform(self.sc.transform(X[:, self.n_prop:]))])
    def score(self, X): return self.m.score(self._z(X))
_core_model = core.model
def _model2(name):
    if name.startswith("cam128_"): return CamHead(k=128, head=name[7:])
    if name.startswith("cam64_"): return CamHead(k=64, head=name[6:])
    if name.startswith("cam_"): return CamHead(head=name[4:])
    return _core_model(name)
core.model = _model2
def prev_block(d):
    """REASSEMBLE temporal context: features of the PREVIOUS segment in the same recording (causal; no labels), plus a has-previous flag"""
    S = d["blocks"]["stat"]; g, sg = d["group"], d["segi"]; key = {(gg, int(s)): i for i, (gg, s) in enumerate(zip(g, sg))}
    P = np.zeros_like(S); has = np.zeros(len(S), np.float32)
    for i, (gg, s) in enumerate(zip(g, sg)):
        j = key.get((gg, int(s) - 1))
        if j is not None: P[i] = S[j]; has[i] = 1
    return np.hstack([P, has[:, None]])
def cam_block(ds, d):
    lab = ds.split(":")[1]; h = np.load(f"runs/system/cache/droidcam_{lab}.npz", allow_pickle=True)["d"].item()
    E = np.stack([h[str(r)][0] if str(r) in h else np.zeros((3, 2, 384), np.float32) for r in d["rowid"]])   # (n, cam, frame, 384)
    last, diff = E[:, :, 1], E[:, :, 1] - E[:, :, 0]
    return np.hstack([last.reshape(len(E), -1), diff.reshape(len(E), -1)]).astype(np.float32)
CFG2 = {"reassemble": {"prev_gbm": (["stat", "post", "PREV"], "gbm"), "prev_rich_bag": (["stat", "rich", "post", "PREV"], "bag5")},
        "droid": {"cam_lr": (["x", "CAM"], "cam_logreg"), "cam_bag": (["x", "CAM"], "cam_bag5"), "cam64_bag": (["x", "CAM"], "cam64_bag5"), "cam64_deep": (["x", "CAM"], "cam64_gbm_deep"), "cam128_deep": (["x", "CAM"], "cam128_gbm_deep"), "cam128_bag": (["x", "CAM"], "cam128_bag5"), "cam128_lr": (["x", "CAM"], "cam128_logreg")}}
def scores2(only=None):
    for ds in DS:
        if only and ds.split(":")[0] not in only: continue
        k = ds.split(":")[0]
        if k not in CFG2: continue
        if k == "droid" and not os.path.exists(f"runs/system/cache/droidcam_{ds.split(':')[1]}.npz"): print("no camera cache yet", ds, flush=True); continue
        d = data.load(ds); y = d["y"].astype(int); g = d["group"]
        extra = {"PREV": prev_block(d)} if k == "reassemble" else {"CAM": cam_block(ds, d)}
        for name, (feats, model) in CFG2[k].items():
            p = f"{CK}/{ds.replace(':', '_')}__{name}.npz"
            if os.path.exists(p): continue
            t0 = time.time(); X = np.nan_to_num(np.hstack([extra[f] if f in extra else d["blocks"][f] for f in feats]).astype(np.float32))
            s, fold, inner = nested(X, y, g, model)
            np.savez_compressed(p, score=s, fold=fold, y=y, **{f"in{i}_rows": inner[i][0] for i in inner}, **{f"in{i}_score": inner[i][1] for i in inner})
            print("scores2", ds, name, "AUC", core.auc(y, s), f"{time.time() - t0:.0f}s", flush=True)
if __name__ == "__main__" and sys.argv[1] == "scores2": os.nice(10); scores2(sys.argv[2:] or None); print("SCORES2 DONE", flush=True)
