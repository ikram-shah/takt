# real_rounds_v2.py <round> — REAL-data plateau v2 rounds (dev only). Keep rule v2: known-type CV caught + unseen-type (leave-one-type-out)
# caught at the 1% point (cut 0.9%). Types: REASSEMBLE verb, HSR outcome; DROID has none. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, glob
ROUND = sys.argv[1]; _a = sys.argv; sys.argv = ["percell.py"]
exec(open("experiments/overnight/cross_check.py").read().split("def generic(")[0]); sys.argv = _a; RN = ROUND
CFG = json.load(open(f"experiments/plateau/real_rounds_v2/{RN}.json")); TS = {"1%": 0.009, "5%": 0.05}; OUTD = ROOT + "/plateau_v2"; os.makedirs(OUTD, exist_ok=True)
SPLIT = CFG.get("split"); NOVCFG = dict(groups=["ft", "grip", "joint"], dur=True)   # novelty features: plain window stats                                          # novelty budget share = 1 - SPLIT (None = no novelty)
def novelty(Fg, Fx, topk=5):
    med = np.median(Fg, 0); sc = 1.4826 * np.median(np.abs(Fg - med), 0) + 1e-9; return np.sort(np.abs((Fx - med) / sc), 1)[:, -topk:].mean(1)
PER_TYPE = bool(CFG.get("per_type_cut"))
def per_type_flags(sb, tb, oof_all, ta, good):
    out = {k: np.zeros(len(sb), bool) for k in TS}
    for t_ in np.unique(tb):
        ref = oof_all[good & (ta == t_)]
        if len(ref) < 30: ref = oof_all[good]
        ref = np.sort(ref); m = tb == t_
        for k, t in TS.items(): out[k][m] = sb[m] > ref[k_conf(len(ref), t) - 1]
    return out
def flags_from(sb, oof_good, nb=None, onv_good=None):
    out = {}
    for k, t in TS.items():
        if SPLIT is None: g = np.sort(oof_good); out[k] = sb > g[k_conf(len(g), t) - 1]
        else:
            gs, gn = np.sort(oof_good), np.sort(onv_good)
            out[k] = (sb > gs[k_conf(len(gs), t * SPLIT) - 1]) | (nb > gn[k_conf(len(gn), t * (1 - SPLIT)) - 1])
    return out
# ---------- next-step features (REASSEMBLE): first 25% (32 steps) of the next segment on the same part
order = M.sort_values(["file", "segi"]).index.to_numpy(); nxt = np.full(len(M), -1)
for i in range(len(order) - 1):
    a, b = order[i], order[i + 1]
    if M.file[a] == M.file[b] and OBJ[a] == OBJ[b]: nxt[a] = b
def next_feats():
    cols = []; s = SEQ[np.maximum(nxt, 0)][:, :32]; F, T = s[:, :, 0:3], s[:, :, 3:6]
    for v in [F[:, :, i] for i in range(3)] + [np.linalg.norm(F, axis=2), np.linalg.norm(T, axis=2), s[:, :, 6] + s[:, :, 7], np.linalg.norm(s[:, :, 8:15], axis=2)]:
        cols += [v.mean(1), v.std(1), v.max(1), v.min(1), v[:, -1] - v[:, 0]]
    X = np.column_stack(cols); X[nxt < 0] = 0.0; return np.column_stack([X, (nxt >= 0).astype(float)])
EXTRA["next"] = next_feats()
def hand_feats():
    """D2: wrist camera inside the step only (frames at start, 50%, 90%, end; nothing after). PCA fit on non-exam rows, no labels."""
    from sklearn.decomposition import PCA
    H = np.full((len(M), 4, 384), np.nan, np.float32); key = {k: i for i, k in enumerate(M.id)}
    for p in glob.glob(f"{ROOT}/hand_emb/*.npz"):
        z = np.load(p); rec = os.path.basename(p)[:-4]
        for s, e in zip(z["seg"], z["emb"]):
            if f"{rec}/{s}" in key: H[key[f"{rec}/{s}"]] = e
    ok = ~np.isnan(H).any((1, 2)); fit = ok & ~TEST; n = lambda a: a / np.linalg.norm(a, axis=-1, keepdims=True)
    out = np.full((len(M), 34), np.nan, np.float32)
    pe = PCA(16, random_state=0).fit(H[fit, 3]); pd_ = PCA(16, random_state=0).fit(H[fit, 3] - H[fit, 0])
    out[ok, :16] = pe.transform(H[ok, 3]); out[ok, 16:32] = pd_.transform(H[ok, 3] - H[ok, 0])
    out[ok, 32] = (n(H[ok, 3]) * n(H[ok, 0])).sum(1); out[ok, 33] = (n(H[ok, 3]) * n(H[ok, 2])).sum(1)
    print("hand rows", int(ok.sum()), "of", len(M), flush=True); return out
if CFG.get("R", {}).get("hand"): EXTRA["hand"] = hand_feats()
def retried(r):
    n = nxt[r]; return n >= 0 and (VERB[n] == VERB[r] or (VERB[n] == "pick" and VERB[r] in ("insert", "place")))
# ---------- cells
def reassemble(train_mask=None):
    global G3
    G3 = json.load(open("experiments/goal06/rounds/r2.json"))["R"]["model"]
    if CFG.get("R", {}).get("next"): G3 = dict(G3, fuse=[dict(x, extra_key="next") for x in G3["fuse"]])
    if CFG.get("R", {}).get("hand"): G3 = dict(G3, fuse=[dict(x, extra_key="hand") for x in G3["fuse"]])
    rows = np.where(~TEST)[0]; rec = M.file.to_numpy()[rows]; fl = {k: np.zeros(len(M), bool) for k in TS}
    for a, b in GroupKFold(5).split(rows, Y[rows], rec):
        A, B = rows[a], rows[b]
        if train_mask is not None: A = A[train_mask[A]]
        good = Y[A] == 0; iL, iP, iN = np.zeros(len(A)), np.zeros(len(A)), np.zeros(len(A)); Xa = None
        for ia, ib in GroupKFold(3).split(A, Y[A], M.file.to_numpy()[A]):
            iL[ib] = fit_pred(G3, 1.0, A[ia], A[ib]); iP[ib] = p_score(A[ia], A[ib], PO, PV, Y, VERB)
            if SPLIT is not None:
                Fa = build_X(NOVCFG, 1.0, A[ia]); Fb = build_X(NOVCFG, 1.0, A[ib]); iN[ib] = novelty(Fa[Y[A[ia]] == 0], Fb)
        bL, bP = fit_pred(G3, 1.0, A, B), p_score(A, B, PO, PV, Y, VERB)
        if CFG.get("R", {}).get("ens_chronos"):   # D3: rank-average G3 with its Chronos-augmented twin
            G3c = dict(G3, fuse=[dict(x, chronos=True) for x in G3["fuse"]]); iC = np.zeros(len(A))
            for ia, ib in GroupKFold(3).split(A, Y[A], M.file.to_numpy()[A]): iC[ib] = fit_pred(G3c, 1.0, A[ia], A[ib])
            bC = fit_pred(G3c, 1.0, A, B)
            iL2 = (pct(iL[good], iL) + pct(iC[good], iC)) / 2; bL2 = (pct(iL[good], bL) + pct(iC[good], bC)) / 2; iL, bL = iL2, bL2
        fa_ = np.maximum(pct(iL[good], iL), pct(iP[good], iP)); fb = np.maximum(pct(iL[good], bL), pct(iP[good], bP))
        nb = onv = None
        if SPLIT is not None:
            FA_, FB_ = build_X(NOVCFG, 1.0, A), build_X(NOVCFG, 1.0, B); nb = novelty(FA_[good], FB_); onv = iN[good]
        f = per_type_flags(fb, VERB[B], fa_, VERB[A], good) if PER_TYPE else flags_from(fb, fa_[good], nb, onv)
        for k in TS: fl[k][B] = f[k]
    return rows, {k: v[rows] for k, v in fl.items()}
BAGN = int(CFG.get("D", {}).get("bag", 1))
class _Bag:
    def __init__(s, n): s.m = [HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced", random_state=k) for k in range(n)]; s.n = n
    def fit(s, X, y):
        for k, m in enumerate(s.m): i = np.random.default_rng(k).choice(len(y), len(y)) if s.n > 1 else np.arange(len(y)); m.fit(X[i], y[i])
        return s
    def predict_proba(s, X): return np.mean([m.predict_proba(X) for m in s.m], 0)
def generic(X, y, groups, train_mask=None, types=None, bag=1):
    gbm_ = (lambda: _Bag(bag)) if bag > 1 else gbm
    fl = {k: np.zeros(len(y), bool) for k in TS}
    for a, b in GroupKFold(5).split(X, y, groups):
        if train_mask is not None: a = a[train_mask[a]]
        oof, onv = np.zeros(len(a)), np.zeros(len(a))
        for ia, ib in GroupKFold(3).split(a, y[a], groups[a]):
            oof[ib] = gbm_().fit(X[a][ia], y[a][ia]).predict_proba(X[a][ib])[:, 1]
            if SPLIT is not None: onv[ib] = novelty(X[a][ia][~y[a][ia]], X[a][ib])
        sb = gbm_().fit(X[a], y[a]).predict_proba(X[b])[:, 1]; ga = ~y[a]
        if PER_TYPE and types is not None:
            f = per_type_flags(sb, types[b], oof, types[a], ga)
            for k in TS: fl[k][b] = f[k]
            continue
        f = flags_from(sb, oof[ga], novelty(X[a][ga], X[b]) if SPLIT is not None else None, onv[ga] if SPLIT is not None else None)
        for k in TS: fl[k][b] = f[k]
    return fl
res = {}
def record(name, y, known, unseen_by_type, types_of):
    d = {k: dict(caught=int(known[k][y].sum()), n_fail=int(y.sum()), flagged=int(known[k][~y].sum()), n_good=int((~y).sum())) for k in TS}
    if unseen_by_type: d["unseen"] = {k: {t: f"{c[k][0]}/{c[k][1]}" for t, c in unseen_by_type.items()} for k in TS}
    if unseen_by_type: d["unseen_caught"] = {k: int(sum(c[k][0] for c in unseen_by_type.values())) for k in TS}
    d["known_by_type"] = {k: {t: int((known[k] & (types_of == t) & y).sum()) for t in np.unique(types_of[y])} for k in TS} if types_of is not None else None
    d["type_n"] = {t: int(((types_of == t) & y).sum()) for t in np.unique(types_of[y])} if types_of is not None else None
    res[name] = d; print(RN, name, {k: (d[k]["caught"], d[k]["n_fail"], d[k]["flagged"], d[k]["n_good"]) for k in TS}, "| unseen", d.get("unseen_caught"), flush=True)
cells = CFG.get("cells", ["R", "H", "D"])
if "R" in cells:
    rows, kf = reassemble(); yR = Y[rows].astype(bool); vt = VERB[rows]; un = {}
    np.savez(f"{OUTD}/{RN}_R_flags.npz", rows=rows, f1=kf["1%"], f5=kf["5%"])
    if CFG.get("R_known_only"): record("REASSEMBLE non-exam", yR, kf, {}, vt); cells = [c for c in cells if c != "R"]
    for v in ("pick", "insert", "remove", "place"):
        tm = ~((Y == 1) & (VERB == v)); _, f = reassemble(train_mask=tm); m = yR & (vt == v); un[v] = {k: (int(f[k][m].sum()), int(m.sum())) for k in TS}
    record("REASSEMBLE non-exam", yR, kf, un, vt)
    ret = np.array([retried(r) for r in rows]); res["REASSEMBLE non-exam"]["not_retried_failures"] = {k: f"{int((kf[k] & yR & ~ret).sum())}/{int((yR & ~ret).sum())}" for k in TS}
if "H" in cells:
    Xh = h_feats(np.arange(len(HY)), ["ft", "joint"])
    if CFG.get("H", {}).get("video"):
        V = {}
        for s in ("train", "val", "test"):
            z = np.load(f"{ROOT}/hsr_video/{s}.npz"); V.update({f"{s}/{n}": e for n, e in zip(z["names"], z["emb"])})
        from sklearn.decomposition import PCA
        E = np.stack([V[n].reshape(-1) if n in V else np.zeros(5 * 384, np.float32) for n in HN]); Xh = np.hstack([Xh, PCA(32, random_state=0).fit_transform(E)])
    if CFG.get("H", {}).get("crop"):                                          # part-region crop after release (hsr_crop.py): 3x384 DINOv2 + 6 motion stats
        V = {}
        for s in ("train", "val", "test"):
            z = np.load(f"{ROOT}/hsr_crop/{s}.npz"); V.update({f"{s}/{n}": e for n, e in zip(z["names"], z["feat"])})
        from sklearn.decomposition import PCA
        E = np.stack([V.get(n, np.full(3 * 384 + 6, np.nan, np.float32)) for n in HN]); ok = ~np.isnan(E).any(1); P = np.full((len(E), 16), np.nan, np.float32)
        P[ok] = PCA(16, random_state=0).fit_transform(E[ok, :1152]); Xh = np.hstack([Xh, P, E[:, 1152:]]); print(RN, "crop rows", int(ok.sum()), "of", len(E), flush=True)
    oc = np.concatenate([Hs[s]["outcome"][Hs[s]["robot"] == "Toyota HSR"] for s in ("train", "val", "test")]); typ = np.array([{0: "ok", 1: "no approach", 2: "no grasp/release", 3: "drop"}[o] for o in oc])
    kf = generic(Xh, HY, np.arange(len(HY)), types=HT); un = {}
    for t in ("no approach", "no grasp/release", "drop"):
        f = generic(Xh, HY, np.arange(len(HY)), train_mask=~(HY & (typ == t)), types=HT); m = HY & (typ == t); un[t] = {k: (int(f[k][m].sum()), int(m.sum())) for k in TS}
    record("Handover Toyota HSR", HY, kf, un, typ)
if "D" in cells:
    for p in sorted(glob.glob(ROOT + "/cells_all/*.npz")):
        z = np.load(p); lab = os.path.basename(p)[:-4]; y = ~z["success"].astype(bool)
        record(f"DROID {lab}", y, generic(np.nan_to_num(z["X"]), y, z["scene"], bag=BAGN), None, None)
json.dump(res, open(f"{OUTD}/{RN}.json", "w"), indent=1)
sp = f"{OUTD}/state.json"; st = json.load(open(sp)) if os.path.exists(sp) else None
def score(r): return sum(v["1%"]["caught"] + v.get("unseen_caught", {}).get("1%", 0) for v in r.values())
if st is None: keep, why = True, "baseline"
else:
    b = {k: st["best"][k] for k in res}; fa_ok = all(v["1%"]["flagged"] / v["1%"]["n_good"] < 0.01 for v in res.values())
    worst = min([(res[c]["known_by_type"]["1%"][t] - b[c]["known_by_type"]["1%"][t]) / res[c]["type_n"][t] for c in res if res[c]["known_by_type"] for t in res[c]["known_by_type"]["1%"]] +
                [(int(res[c]["unseen"]["1%"][t].split("/")[0]) - int(b[c]["unseen"]["1%"][t].split("/")[0])) / int(res[c]["unseen"]["1%"][t].split("/")[1]) for c in res if "unseen" in res[c] for t in res[c]["unseen"]["1%"]] + [0])
    keep = score(res) > score(b) and fa_ok and worst >= -0.02; why = dict(score=(score(res), score(b)), fa_ok=fa_ok, worst_type_change=round(worst, 4))
json.dump(dict(best=dict((st or {}).get("best", {}), **res) if keep else st["best"], log=(st or {}).get("log", []) + [dict(round=RN, kept=keep, why=str(why))]), open(sp, "w"), indent=1)
print(RN, "KEPT" if keep else "reverted", why, flush=True)
