# g4lib.py — Goal 04 helpers (runs in Colab; data in Drive takt_goal02). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# Same features/models/validation as Goal 02 (JOURNAL.md), plus: thresholds at several false-alarm targets,
# multi-step chains, residual-vs-template features, per-verb models, fusion.
import os, glob, json, re, time, hashlib
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score

ROOT = os.environ.get("G4_ROOT", "runs/g4")          # host fallback (Colab: /content/drive/MyDrive/takt_goal02)
SEQ_DIR = ROOT + "/seq"
OUT = ROOT + "/out"; os.makedirs(OUT, exist_ok=True)
REPO = os.environ.get("G4_REPO", ".")
VERBS = ["pick", "insert", "remove", "place"]
FA_TARGETS = (0.01, 0.03, 0.05, 0.10)
STOP = {"the","a","an","up","from","into","in","on","onto","to","out","of","board","it","and","then","now","i","will","am","going"}

def parse(text):
    t = re.sub(r"[^a-z0-9 ]", " ", str(text).lower())
    verb = next((v for v in VERBS if re.search(rf"\b{v}", t)), "other")
    obj = " ".join(w for w in t.split() if w not in STOP and not any(w.startswith(v) for v in VERBS))
    return verb, obj or "?"

# ---------------- data ----------------
Ms, Ss = [], []
for p in sorted(glob.glob(SEQ_DIR + "/*.csv")):
    try: m = pd.read_csv(p)
    except pd.errors.EmptyDataError: continue
    if len(m): Ms.append(m); Ss.append(np.load(p[:-4] + ".npz")["seq"])
M = pd.concat(Ms, ignore_index=True); SEQ = np.concatenate(Ss).astype(np.float32)
M["verb"], M["object"] = zip(*M.text.map(parse)); M["fail"] = (~M.success.astype(bool)).astype(int)
M["dur"] = M.end - M.start; M["id"] = M.file + "/" + M.seg.astype(str); M["segi"] = M.seg.astype(int)
def _load_lock():
    """rebuild the lock from experiments/LOCKED_TEST.md (ids, parts) + the official splits.zip (sessions)"""
    import io, zipfile, requests
    txt = open(REPO + "/experiments/LOCKED_TEST.md").read()
    ids = [l.strip() for l in txt.split("## Test segment ids")[1].split("```")[1].splitlines() if l.strip()]
    parts = ["medium gear", "round peg 3", "small gear", "square peg 4"]
    assert "**TEST_PARTS:** medium gear, round peg 3, small gear, square peg 4" in txt
    cache = ROOT + "/splits.zip"
    if not os.path.exists(cache):
        open(cache, "wb").write(requests.get("https://researchdata.tuwien.ac.at/records/0ewrv-8cb44/files/splits.zip?download=1", timeout=60).content)
    z = zipfile.ZipFile(cache)
    sess = [x.strip().removesuffix(".h5") for x in z.read("test_split1.txt").decode().splitlines() if x.strip()]
    return dict(ids=ids, test_parts=parts, test_sessions=sess,
                sha256="364cbc9ef529f0bb41c2be88982491cfcc73ad92064bfbdf1019159110ad9460")
LOCK = _load_lock()
TEST = M.id.isin(set(LOCK["ids"])).to_numpy()
DEV = (~M.file.isin(set(LOCK["test_sessions"])) & ~M.object.isin(set(LOCK["test_parts"]))).to_numpy()
assert TEST.sum() == 261 and M.fail[TEST].sum() == 40 and DEV.sum() == 2882
assert hashlib.sha256("\n".join(sorted(M.id[TEST])).encode()).hexdigest() == LOCK["sha256"]
VOH = np.stack([(M.verb == v).to_numpy().astype(np.float32) for v in VERBS], 1)
VERB = M.verb.to_numpy(); Y = M.fail.to_numpy(); OBJ = M.object.to_numpy()
dev = np.where(DEV)[0]; tst = np.where(TEST)[0]

# chains: consecutive segments of one recording that handle the same part (pick->insert, remove->place, retries).
# A chain ends when the operator moves to another part (the part is released or set aside).
M = M.sort_values(["file", "segi"]).reset_index().rename(columns={"index": "row"}).set_index("row").sort_index()
order = M.sort_values(["file", "segi"]).index.to_numpy()
chain = np.zeros(len(M), int); cid = -1; prev = (None, None)
for r in order:
    key = (M.file[r], M.object[r])
    if key != prev: cid += 1; prev = key
    chain[r] = cid
M["chain"] = chain; CHAIN = chain; SEGI = M.segi.to_numpy()

# ---------------- features ----------------
def series(seq, groups, base=False):
    s = {}
    F, T = seq[:, :, 0:3].copy(), seq[:, :, 3:6].copy()
    if base: F -= F[:, :1]; T -= T[:, :1]
    if "ft" in groups:
        for i in range(3): s[f"F{i}"] = F[:, :, i]; s[f"T{i}"] = T[:, :, i]
        s["Fn"] = np.linalg.norm(F, axis=2); s["Tn"] = np.linalg.norm(T, axis=2)
    if "ftn" in groups: s["Fn"] = np.linalg.norm(F, axis=2); s["Tn"] = np.linalg.norm(T, axis=2)
    if "grip" in groups: s["grip"] = seq[:, :, 6] + seq[:, :, 7]
    if "joint" in groups:
        s["jv"] = np.linalg.norm(seq[:, :, 8:15], axis=2)
        for i in range(7): s[f"je{i}"] = seq[:, :, 15 + i]
    if "jointvel" in groups:
        for i in range(7): s[f"jv{i}"] = seq[:, :, 8 + i]
    return s

def stats_of(v):
    d = np.abs(np.diff(v, axis=1))
    return [v.max(1), v.min(1), v.mean(1), v.std(1), v[:, 0], v[:, -1], d.max(1)]

def stat_feats(seq, cfg, frac):
    n = max(2, int(round(seq.shape[1] * frac))); x = seq[:, :n]; cols = []
    for v in series(x, cfg["groups"], cfg.get("base", False)).values(): cols += stats_of(v)
    return np.stack(cols, 1)

# residual vs the mean successful trace of the same verb (time-normalised: every segment is already resampled
# start->end onto 128 steps, i.e. a linear time warp). Templates are built from the TRAINING rows only.
def make_templates(rows, cfg, frac):
    n = max(2, int(round(SEQ.shape[1] * frac))); tm = {}
    ok = rows[Y[rows] == 0]
    for v in VERBS + ["other"]:
        r = ok[VERB[ok] == v]
        if len(r) < 5: r = ok
        s = series(SEQ[r][:, :n], cfg["res_groups"])
        tm[v] = {k: (a.mean(0), a.std(0) + 1e-6) for k, a in s.items()}
    return tm

def resid_feats(rows, cfg, frac, tm):
    n = max(2, int(round(SEQ.shape[1] * frac))); s = series(SEQ[rows][:, :n], cfg["res_groups"]); cols = []
    vb = VERB[rows]
    for k, a in s.items():
        mu = np.stack([tm[v][k][0] for v in vb]); sd = np.stack([tm[v][k][1] for v in vb]); z = (a - mu) / sd
        cols += [np.sqrt((z ** 2).mean(1)), np.abs(z).max(1), z.mean(1), z[:, -max(2, n // 4):].mean(1)]
    return np.stack(cols, 1)

def rich_traces(seqs):
    """rich per-trace features (as sim round s1) on a list of (n, T) series"""
    cols = []
    for v in seqs:
        q = np.percentile(v, [10, 25, 50, 75, 90], axis=1); cols += list(q)
        f = np.abs(np.fft.rfft(v - v.mean(1, keepdims=True), axis=1)); cols += [f[:, 1:4].sum(1), f[:, 4:12].sum(1), f[:, 12:32].sum(1), f[:, 32:].sum(1)]
        cols += [np.argmax(v, 1) / v.shape[1], np.argmin(v, 1) / v.shape[1]]
        Q = v.shape[1] // 4
        for k in range(4): cols += [v[:, k * Q:(k + 1) * Q].mean(1), v[:, k * Q:(k + 1) * Q].std(1)]
        dd = np.diff(v, axis=1); cols += [np.sort(dd, 1)[:, -3:].mean(1), np.sort(dd, 1)[:, :3].mean(1)]
    return np.column_stack(cols)
def rich_feats(seq):
    F, T = seq[:, :, 0:3], seq[:, :, 3:6]
    return rich_traces([F[:, :, i] for i in range(3)] + [T[:, :, i] for i in range(3)] + [np.linalg.norm(F, axis=2), np.linalg.norm(T, axis=2),
                        seq[:, :, 6] + seq[:, :, 7], np.linalg.norm(seq[:, :, 8:15], axis=2)])

EXTRA = {}
def build_X(cfg, frac, rows, tm=None):
    X = np.hstack([stat_feats(SEQ[rows], cfg, frac), VOH[rows]])
    if cfg.get("dur") and frac == 1.0: X = np.hstack([X, M.dur.to_numpy()[rows, None]])
    if cfg.get("res_groups"): X = np.hstack([X, resid_feats(rows, cfg, frac, tm)])
    if cfg.get("extra_o") and frac == 1.0: X = np.hstack([X, o_feats(rows)])
    if cfg.get("rich"): X = np.hstack([X, rich_feats(SEQ[rows][:, :max(2, int(round(128 * frac)))])])   # plateau A1
    if cfg.get("extra_key") and frac == 1.0: X = np.hstack([X, EXTRA[cfg["extra_key"]][rows]])   # plateau v2 (e.g. next-step features)
    if cfg.get("chronos") and frac == 1.0:   # plateau A3: frozen Chronos-Bolt-small embeddings (PCA 8 per channel)
        global _CHR
        if "_CHR" not in globals(): _CHR = np.load(ROOT + "/chronos_reassemble.npy")
        X = np.hstack([X, _CHR[rows]])   # goal06: end-state / pose / post-window features (o_feats from goal05/layers.py)
    return np.nan_to_num(X)

# ---------------- models ----------------
def gbm(): return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced", random_state=0)

def fit_pred(cfg, frac, a, b):
    """fit on rows a, return P(fail) for rows b"""
    if cfg.get("fuse"):  # average the logits of two sub-models
        ps = [fit_pred(sub, frac, a, b) for sub in cfg["fuse"]]
        lg = np.mean([np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))) for p in ps], 0)
        return 1 / (1 + np.exp(-lg))
    tm = make_templates(a, cfg, frac) if cfg.get("res_groups") else None
    if cfg.get("per_verb"):
        out = np.zeros(len(b)); Xa = build_X(cfg, frac, a, tm); Xb = build_X(cfg, frac, b, tm)
        for v in set(VERB[b]):
            ia, ib = VERB[a] == v, VERB[b] == v
            if ia.sum() < 30 or Y[a][ia].sum() < 5:   # too few examples for its own model: use the pooled one
                out[ib] = gbm().fit(Xa, Y[a]).predict_proba(Xb[ib])[:, 1]
            else:
                out[ib] = gbm().fit(Xa[ia], Y[a][ia]).predict_proba(Xb[ib])[:, 1]
        return out
    m = gbm().fit(build_X(cfg, frac, a, tm), Y[a]); return m.predict_proba(build_X(cfg, frac, b, tm))[:, 1]

def inner_oof(cfg, frac, rows):
    oof = np.zeros(len(rows))
    for a, b in GroupKFold(3).split(rows, Y[rows], OBJ[rows]): oof[b] = fit_pred(cfg, frac, rows[a], rows[b])
    return oof

def thr_at(oof_succ, fa): return float(np.quantile(oof_succ, 1 - fa))

def boot_rate(flags, n=2000, seed=0):
    flags = np.asarray(flags, bool)
    if len(flags) == 0: return (np.nan, np.nan)
    r = np.random.default_rng(seed); return tuple(np.quantile([r.choice(flags, len(flags)).mean() for _ in range(n)], [0.025, 0.975]))

def validate(cfg, frac, inner_fa=0.03):
    """outer GroupKFold(5) by part on the dev pool; cut from inner folds at inner_fa. Returns summary + OOF scores."""
    rows = dev; y = Y[rows]; sc = np.zeros(len(rows)); fl = np.zeros(len(rows), bool)
    for a, b in GroupKFold(5).split(rows, y, OBJ[rows]):
        io = inner_oof(cfg, frac, rows[a]); t = thr_at(io[y[a] == 0], inner_fa)
        sc[b] = fit_pred(cfg, frac, rows[a], rows[b]); fl[b] = sc[b] > t
    pl = VERB[rows] == "place"
    res = dict(frac=frac, catch=float(fl[y == 1].mean()), ci=boot_rate(fl[y == 1]), fa=float(fl[y == 0].mean()),
               auroc=float(roc_auc_score(y, sc)), place_catch=float(fl[(y == 1) & pl].mean()), place_n=int(((y == 1) & pl).sum()))
    return res, sc, fl

def short(d): return json.dumps(d, default=lambda v: round(float(v), 3) if np.isscalar(v) else [round(float(x), 3) for x in v])
print("g4lib ok:", len(M), "segments;", int(TEST.sum()), "test;", int(DEV.sum()), "dev;", int(CHAIN.max()) + 1, "chains")
