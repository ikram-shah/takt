# probe_lib.py — DEV-ONLY loader + the goal06 r2 REASSEMBLE checker, for fail-fast modality probes.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
#
# Exam safety (EXAM.md, goal06): recordings of the official test sessions (splits.zip test_split1.txt) are never
# opened — not their sequences, not their metadata. The REASSEMBLE exam ids all live in those sessions. Rows of the
# exam's 4 test parts inside dev sessions ("cross terms", neither dev nor exam) are read only as metadata, so the
# part chains are built exactly as g4lib builds them. Asserts: dev pool = 2,882 segments / 299 failures (the locked
# goal06 numbers) and no dev id appears in EXAM.md.
import os, glob, json, re, zipfile
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold

ROOT = "runs/g4"; SEQ_DIR = ROOT + "/seq"
VERBS = ["pick", "insert", "remove", "place"]
TEST_PARTS = {"medium gear", "round peg 3", "small gear", "square peg 4"}
STOP = {"the","a","an","up","from","into","in","on","onto","to","out","of","board","it","and","then","now","i","will","am","going"}

def parse(text):
    t = re.sub(r"[^a-z0-9 ]", " ", str(text).lower())
    verb = next((v for v in VERBS if re.search(rf"\b{v}", t)), "other")
    obj = " ".join(w for w in t.split() if w not in STOP and not any(w.startswith(v) for v in VERBS))
    return verb, obj or "?"

TEST_SESSIONS = {x.strip().removesuffix(".h5") for x in
                 zipfile.ZipFile(ROOT + "/splits.zip").read("test_split1.txt").decode().splitlines() if x.strip()}
EXAM_IDS = set(open("experiments/EXAM.md").read().split("## REASSEMBLE ids")[1].split("```")[1].split())

# ---- load dev sessions only ----
Ms, Ss = [], []
for p in sorted(glob.glob(SEQ_DIR + "/*.csv")):
    name = os.path.basename(p)[:-4]
    if name in TEST_SESSIONS:
        continue                                   # exam sessions: never opened
    try: m = pd.read_csv(p)
    except pd.errors.EmptyDataError: continue
    if len(m): Ms.append(m); Ss.append(np.load(p[:-4] + ".npz")["seq"])
ALL = pd.concat(Ms, ignore_index=True); ALLSEQ = np.concatenate(Ss).astype(np.float32)
ALL["verb"], ALL["object"] = zip(*ALL.text.map(parse))
ALL["fail"] = (~ALL.success.astype(bool)).astype(int); ALL["dur"] = ALL.end - ALL.start
ALL["id"] = ALL.file + "/" + ALL.seg.astype(str); ALL["segi"] = ALL.seg.astype(int)
# chains exactly as g4lib: consecutive segments of one recording on the same part (cross-term rows included here)
o = ALL.sort_values(["file", "segi"]).index.to_numpy(); ch = np.zeros(len(ALL), int); cid, prev = -1, None
for r in o:
    key = (ALL.file[r], ALL.object[r])
    if key != prev: cid += 1; prev = key
    ch[r] = cid
ALL["chain"] = ch
keep = ~ALL.object.isin(TEST_PARTS)
M = ALL[keep].reset_index(drop=True); SEQ = ALLSEQ[keep.to_numpy()]
del ALLSEQ
assert len(M) == 2882 and M.fail.sum() == 299, (len(M), M.fail.sum())
assert not (set(M.id) & EXAM_IDS), "exam id in dev"
VERB = M.verb.to_numpy(); Y = M.fail.to_numpy(); OBJ = M.object.to_numpy(); CHAIN = M.chain.to_numpy()
SEGI = M.segi.to_numpy(); DUR = M.dur.to_numpy()
VOH = np.stack([(VERB == v).astype(np.float32) for v in VERBS], 1)
dev = np.arange(len(M))

# ---- r2 features (copied from goal04/g4lib.py) ----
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

def stat_feats(seq, cfg):
    cols = []
    for v in series(seq, cfg["groups"], cfg.get("base", False)).values(): cols += stats_of(v)
    return np.stack(cols, 1)

def make_templates(rows, cfg):
    tm = {}; ok = rows[Y[rows] == 0]
    for v in VERBS + ["other"]:
        r = ok[VERB[ok] == v]
        if len(r) < 5: r = ok
        s = series(SEQ[r], cfg["res_groups"]); tm[v] = {k: (a.mean(0), a.std(0) + 1e-6) for k, a in s.items()}
    return tm

def resid_feats(rows, cfg, tm):
    s = series(SEQ[rows], cfg["res_groups"]); cols = []; vb = VERB[rows]; n = SEQ.shape[1]
    for k, a in s.items():
        mu = np.stack([tm[v][k][0] for v in vb]); sd = np.stack([tm[v][k][1] for v in vb]); z = (a - mu) / sd
        cols += [np.sqrt((z ** 2).mean(1)), np.abs(z).max(1), z.mean(1), z[:, -max(2, n // 4):].mean(1)]
    return np.stack(cols, 1)

def build_X(cfg, rows, tm=None):
    X = np.hstack([stat_feats(SEQ[rows], cfg), VOH[rows]])
    if cfg.get("dur"): X = np.hstack([X, DUR[rows, None]])
    if cfg.get("res_groups"): X = np.hstack([X, resid_feats(rows, cfg, tm)])
    return np.nan_to_num(X)

def gbm(): return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced", random_state=0)

R2 = {"fuse": [{"groups": ["ft", "grip"], "dur": True, "res_groups": ["ftn", "grip"]},
               {"groups": ["jointvel", "joint"], "dur": True, "res_groups": ["ftn", "grip"]}]}

def fit_pred(cfg, a, b):
    if cfg.get("fuse"):
        ps = [fit_pred(sub, a, b) for sub in cfg["fuse"]]
        lg = np.mean([np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))) for p in ps], 0)
        return 1 / (1 + np.exp(-lg))
    tm = make_templates(a, cfg) if cfg.get("res_groups") else None
    return gbm().fit(build_X(cfg, a, tm), Y[a]).predict_proba(build_X(cfg, b, tm))[:, 1]

def inner_oof(cfg, rows):
    oof = np.zeros(len(rows))
    for a, b in GroupKFold(3).split(rows, Y[rows], OBJ[rows]): oof[b] = fit_pred(cfg, rows[a], rows[b])
    return oof

def pct(ref_good, x):
    r = np.sort(ref_good); return np.searchsorted(r, x, side="left") / len(r)

def r2_dev(target=0.05):
    """goal06 eval_R for r2 (single layer L@1.0) on dev: returns flags, fused percentile scores (out of fold)."""
    flags = np.zeros(len(M), bool); fused = np.full(len(M), np.nan)
    for a, b in GroupKFold(5).split(dev, Y[dev], OBJ[dev]):
        A, B = dev[a], dev[b]; sa, sb = inner_oof(R2, A), fit_pred(R2, A, B); good = Y[A] == 0
        pa, pb = pct(sa[good], sa), pct(sa[good], sb); fused[B] = pb
        chA = CHAIN[A]; cm = np.sort([pa[chA == c].max() for c in np.unique(chA) if Y[A][chA == c].sum() == 0])
        q = float(cm[max(int(np.ceil(len(cm) * (1 - target))) - 1, 0)]); flags[B] = pb > q
    return flags, fused

def chain_caught(flags, rows=dev):
    """failed step caught if flagged at that step or a later step of its chain; plus good-chain false alarms"""
    caught = {}; fa = []
    for c in np.unique(CHAIN[rows]):
        m = rows[CHAIN[rows] == c]; m = m[np.argsort(SEGI[m])]
        for k in range(len(m)):
            if Y[m[k]] == 1: caught[m[k]] = bool(flags[m[k:]].any())
        if Y[m].sum() == 0: fa.append(bool(flags[m].any()))
    return caught, np.array(fa)
