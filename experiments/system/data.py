# data.py — dataset adapters for the experiment system. `python experiments/system/data.py build` materialises label-free
# feature blocks + metadata into runs/system/cache/<ds>.npz once; the runner reads only these caches (hashed into every result).
# Unsupervised projections (PCA) are fitted on the SEARCH split only. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, glob, hashlib
import numpy as np

CACHE = "runs/system/cache"; SEALED = "runs/system/sealed"; SEALED_MAN = "experiments/system/splits/SEALED_MANIFEST.json"
# feature blocks: name -> tags. reads_after_step = uses data after the step ends that the operator influences (never keepable);
# post_window = robot's own sensors in the 1 s after the step (robot-valid, reported).
BLOCKS = {
    "reassemble": {"stat": {}, "rich": {}, "chronos": {}, "post": {"post_window": True}, "hand": {}, "next": {"reads_after_step": True}},
    "hsr": {"ftj": {}, "quarters": {}, "crop": {"post_window": True}},
    "droid": {"x": {}},
    "cria": {"ft": {}, "pose": {}, "q": {}, "contact": {}, "end": {}},
    "cria_lto": {"ft": {}, "pose": {"reads_outcome_state": True}, "q": {}, "contact": {}, "end": {"reads_outcome_state": True}},
    "ur5fail": {"before": {}, "after": {"after_step_image": True}, "change": {"after_step_image": True}, "subtask": {}},
    "sim": {"robot": {}, "tap": {"sensor": True}, "cam": {"sensor": True}},
}

def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def datasets():
    out = ["reassemble", "hsr", "cria", "ur5fail"] + [f"droid:{os.path.basename(p)[:-4]}" for p in sorted(glob.glob("runs/g4/cells_all/*.npz"))]
    return out

def base(ds): return "sim" if ds.startswith("sim") else ds
def cache_path(ds): return f"{CACHE}/{base(ds).replace(':', '_')}.npz"

def load(ds):
    """returns dict: y, ftype, group, task, blocks{name: X}, meta arrays (REASSEMBLE: chain, segi, verb, next_row, retried), data_sha"""
    p = cache_path(ds); z = np.load(p, allow_pickle=False); d = {k: z[k] for k in z.files}
    d["blocks"] = {k[2:]: d.pop(k) for k in list(d) if k.startswith("B_")}; d["data_sha"] = sha_file(p); d["name"] = ds
    sys.path.insert(0, os.path.dirname(__file__)); import splits
    sp, mk = splits.masks(base(ds), d["group"]); assert not mk["sealed"].any(), f"{ds}: a sealed group is in the working cache"
    d["split"] = mk; d["split_sha"] = splits.split_sha(base(ds)); return d

def block_tags(ds, name): return BLOCKS[ds.split(":")[0]].get(name, {})

# ----------------------------------------------------------------------------------------------------------------- build
def _pca_on(E, fit_rows, k):
    from sklearn.decomposition import PCA
    ok = ~np.isnan(E).any(1); out = np.full((len(E), k), np.nan, np.float32); fr = fit_rows & ok
    p = PCA(k, random_state=0).fit(E[fr]); out[ok] = p.transform(E[ok]); return out

def build_reassemble():
    _a = sys.argv; sys.argv = ["layers.py", "none"]; g = {"__name__": "lay"}
    exec(open("experiments/goal05/layers.py").read(), g); sys.argv = _a
    M, SEQ, Y, VERB, OBJ, TEST = g["M"], g["SEQ"], g["Y"], g["VERB"], g["OBJ"], g["TEST"]
    rows = np.where(~TEST)[0]                                      # the locked test (261 segments) is never loaded
    # next attempt on the same part (operator behaviour) and retried flag, as in plateau v2
    order = M.sort_values(["file", "segi"]).index.to_numpy(); nxt = np.full(len(M), -1)
    for i in range(len(order) - 1):
        a, b = order[i], order[i + 1]
        if M.file[a] == M.file[b] and OBJ[a] == OBJ[b]: nxt[a] = b
    ret = np.array([nxt[r] >= 0 and (VERB[nxt[r]] == VERB[r] or (VERB[nxt[r]] == "pick" and VERB[r] in ("insert", "place"))) for r in range(len(M))])
    stat = np.hstack([g["stat_feats"](SEQ, dict(groups=["ft", "grip", "joint"]), 1.0), g["VOH"], M.dur.to_numpy()[:, None]])
    B = dict(stat=stat, rich=g["rich_feats"](SEQ), chronos=np.load("runs/g4/chronos_reassemble.npy"), post=g["o_feats"](np.arange(len(M))))
    s = SEQ[np.maximum(nxt, 0)][:, :32]; F, T = s[:, :, 0:3], s[:, :, 3:6]; cols = []
    for v in [F[:, :, i] for i in range(3)] + [np.linalg.norm(F, axis=2), np.linalg.norm(T, axis=2), s[:, :, 6] + s[:, :, 7], np.linalg.norm(s[:, :, 8:15], axis=2)]:
        cols += [v.mean(1), v.std(1), v.max(1), v.min(1), v[:, -1] - v[:, 0]]
    nx = np.column_stack(cols); nx[nxt < 0] = 0; B["next"] = np.column_stack([nx, nxt >= 0])
    H = np.full((len(M), 4, 384), np.nan, np.float32); key = {k: i for i, k in enumerate(M.id)}
    for p in glob.glob("runs/g4/hand_emb/*.npz"):
        z = np.load(p); rec = os.path.basename(p)[:-4]
        for s_, e in zip(z["seg"], z["emb"]):
            if f"{rec}/{s_}" in key: H[key[f"{rec}/{s_}"]] = e
    meta = dict(y=Y.astype(np.int8), ftype=VERB.astype(str), group=M.file.to_numpy().astype(str), task=VERB.astype(str),
                chain=g["CHAIN"], segi=g["SEGI"], verb=VERB.astype(str), next_row=nxt, retried=ret, rowid=M.id.to_numpy().astype(str))
    sel = {k: (v[rows] if len(v) == len(M) else v) for k, v in meta.items()}
    remap = np.full(len(M), -1); remap[rows] = np.arange(len(rows)); sel["next_row"] = np.where(nxt[rows] >= 0, remap[np.maximum(nxt[rows], 0)], -1)
    return sel, {k: v[rows] for k, v in B.items()}, dict(hand_raw=H[rows])

def build_hsr():
    _a = sys.argv; sys.argv = ["layers.py", "none"]; g = {"__name__": "lay"}
    src = open("experiments/goal05/layers.py").read(); exec(src, g)
    loop = open("experiments/goal06/loop.py").read(); hs = loop.split("# ---------------- Handover HSR dev ----------------")[1].split("def h_feats")[0]
    exec(hs, g); exec("def h_feats" + loop.split("def h_feats")[1].split("\n\n")[0], g); sys.argv = _a
    HY, HT, HN = g["HY"], g["HT"], g["HN"]; n = len(HY)
    oc = np.concatenate([g["Hs"][s]["outcome"][g["Hs"][s]["robot"] == "Toyota HSR"] for s in ("train", "val", "test")])
    typ = np.array([{0: "ok", 1: "no approach", 2: "no grasp/release", 3: "drop"}[o] for o in oc])
    ftj = g["h_feats"](np.arange(n), ["ft", "joint"]); q = g["h_feats"](np.arange(n), ["ft", "joint", "quarters"])
    V = {}
    for s in ("train", "val", "test"):
        z = np.load(f"runs/g4/hsr_crop/{s}.npz"); V.update({f"{s}/{nm}": e for nm, e in zip(z["names"], z["feat"])})
    E = np.stack([V.get(nm, np.full(3 * 384 + 6, np.nan, np.float32)) for nm in HN])
    meta = dict(y=HY.astype(np.int8), ftype=typ, group=HN.astype(str), task=HT.astype(str), rowid=HN.astype(str))
    return meta, dict(ftj=ftj, quarters=q), dict(crop_raw=E)

def build_droid(lab):
    z = np.load(f"runs/g4/cells_all/{lab}.npz")
    y = (~z["success"].astype(bool)).astype(np.int8)
    meta = dict(y=y, ftype=np.array(["none"] * len(y)), group=z["scene"].astype(str), task=np.array(["none"] * len(y)), rowid=z["path"].astype(str))
    return meta, dict(x=np.nan_to_num(z["X"]).astype(np.float32)), {}

def _resample(a, n=128):
    a = np.asarray(a, np.float32)
    if len(a) < 2: a = np.repeat(a.reshape(1, -1), 2, 0)
    t = np.linspace(0, len(a) - 1, n); i = np.floor(t).astype(int); j = np.minimum(i + 1, len(a) - 1); w = (t - i)[:, None]
    return a[i] * (1 - w) + a[j] * w

def build_cria():
    """CRIA (Joringell/CRIA, CC BY 4.0), insertion tasks. One row = one insertion episode; failure = episode_label 0.
    Leak unit: blocks of 10 consecutive episodes of a task (collection sessions are not released; consecutive episodes share setup)."""
    import pandas as pd
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "sim")); from sensors import trace_stats
    rows = []
    for p in sorted(glob.glob("runs/system/raw/cria/insert/*/data/chunk-*/episode_*.parquet")):
        task = p.split("/")[-4]; df = pd.read_parquet(p); ep = int(df.episode_index.iloc[0])
        W = np.concatenate([np.stack(w)[:n] for w, n in zip(df["observation.state.wrench_filtered_chunk"], df["observation.state.wrench_chunk_valid_len"])]).astype(np.float32)
        P = np.stack(df["observation.state.ee_pose"]).astype(np.float32); G = np.stack(df["observation.state.gripper_state"]).astype(np.float32).reshape(len(df), -1)
        Q = np.stack(df["observation.state.q"]).astype(np.float32); il = df.interaction_label.to_numpy()
        on = np.where(il == 1)[0]; Wc = W[int(on[0] / len(df) * len(W)):] if len(on) else W            # from interaction onset on
        n = len(df); tail = slice(int(0.85 * n), n); Wt = W[int(0.85 * len(W)):]
        rows.append(dict(task=task, ep=ep, y=int(df.episode_label.iloc[0] == 0), src=int(df.source_id.iloc[0]), dur=n / 30.0,
                         ft=_resample(W), pose=_resample(np.hstack([P, G])), q=_resample(Q), ftc=_resample(Wc, 64), end=np.hstack([_resample(Wt, 32), _resample(np.hstack([P[tail], G[tail]]), 32)])))
    st = lambda k: trace_stats(np.stack([r[k] for r in rows]))
    B = dict(ft=st("ft"), pose=np.hstack([st("pose"), np.array([[r["dur"]] for r in rows], np.float32)]), q=st("q"), contact=st("ftc"), end=st("end"))
    task = np.array([r["task"] for r in rows]); y = np.array([r["y"] for r in rows], np.int8)
    meta = dict(y=y, ftype=task, group=np.array([f"{r['task']}/b{r['ep'] // 10:03d}" for r in rows]), task=task,
                rowid=np.array([f"{r['task']}/{r['ep']}/src{r['src']}" for r in rows]))
    return meta, B, {}

def build_cria_lto():
    """CRIA leave-task-out (after the b03_cria judge FAIL): search = insert_ni + insert_plug_2, validation = insert_plug_3,
    sealed = insert_typec. Group = a same-outcome, same-source run of consecutive episodes within a task (stand-in for the
    unreleased collection session), so CV inside search never splits a session."""
    meta, B, raw = build_cria(); t = meta["task"]; ep = np.array([int(r.split("/")[1]) for r in meta["rowid"]]); src = np.array([r.split("/")[2] for r in meta["rowid"]])
    grp = np.empty(len(t), object)
    for task in np.unique(t):
        idx = np.where(t == task)[0]; idx = idx[np.argsort(ep[idx])]; k = 0
        for a, b in zip(idx, np.r_[idx[1:], -1]):
            grp[a] = f"{task}/run{k:02d}"
            if b >= 0 and (meta["y"][b] != meta["y"][a] or src[b] != src[a]): k += 1
    meta["group"] = grp.astype(str)
    sp = dict(dataset="cria_lto", note="leave-task-out; groups = same-outcome same-source runs", search=sorted({g for g in meta["group"] if g.split("/")[0] in ("insert_ni", "insert_plug_2")}),
              validation=sorted({g for g in meta["group"] if g.startswith("insert_plug_3/")}), sealed=sorted({g for g in meta["group"] if g.startswith("insert_typec/")}))
    sys.path.insert(0, os.path.dirname(__file__)); import splits
    sp["sha"] = {k: splits._h(sp[k]) for k in ("search", "validation", "sealed")}
    if not os.path.exists(splits.path("cria_lto")): os.makedirs(splits.SPLIT_DIR, exist_ok=True); json.dump(sp, open(splits.path("cria_lto"), "w"), indent=0)
    return meta, B, raw

def build_ur5fail():
    """UR5-Fail (Pacaud et al. 2026, Apache 2.0): one row = one subtask with BEFORE/AFTER images from 3 views (frozen DINOv2 CLS).
    Leak unit: taskvar + episode. ftype = failure mode (successes 'ok'); task = the subtask's first word (grasp / move / put ...)."""
    L = [json.loads(l) for l in open("runs/system/raw/ur5fail/ur5fail_test/metadata_execution.jsonl")]; z = np.load("runs/system/raw/ur5fail/emb.npz")
    L = [L[i] for i in z["idx"]]; E = z["emb"]
    y = np.array([int(r["execution_reward"] == 0) for r in L], np.int8)
    meta = dict(y=y, ftype=np.array([r["failure_mode"] if yy else "ok" for r, yy in zip(L, y)]), group=np.array([f"{r['taskvar']}/{r['episode_id']}" for r in L]),
                task=np.array([r["detailed_subtask_name"].split()[0].lower() for r in L]), rowid=np.array([f"{r['taskvar']}/{r['episode_id']}/{r['detailed_subtask_name']}" for r in L]))
    return meta, {}, dict(ur5_raw=E)

def build(ds):
    sys.path.insert(0, os.path.dirname(__file__)); import splits
    kind = ds.split(":")[0]
    meta, B, raw = {"reassemble": build_reassemble, "hsr": build_hsr, "cria": build_cria, "cria_lto": build_cria_lto, "ur5fail": build_ur5fail}[kind]() if kind != "droid" else build_droid(ds.split(":")[1])
    sp = splits.make(ds, meta["group"], meta["y"])                            # writes/validates the split file
    search = np.isin(meta["group"], sp["search"])
    if "hand_raw" in raw:                                                     # wrist camera inside the step: PCA fit on search rows only
        H = raw["hand_raw"]; e, d0 = H[:, 3], H[:, 3] - H[:, 0]; nrm = lambda a: a / np.linalg.norm(a, axis=-1, keepdims=True)
        cos = np.column_stack([(nrm(H[:, 3]) * nrm(H[:, 0])).sum(1), (nrm(H[:, 3]) * nrm(H[:, 2])).sum(1)])
        B["hand"] = np.hstack([_pca_on(e, search, 16), _pca_on(d0, search, 16), cos]).astype(np.float32)
    if "ur5_raw" in raw:                                                      # before / after / change, PCA fit on search rows only
        E = raw["ur5_raw"]; bef, aft = E[:, 0].mean(1), E[:, 1].mean(1); nrm = lambda a: a / np.linalg.norm(a, axis=-1, keepdims=True)
        cos = (nrm(E[:, 0]) * nrm(E[:, 1])).sum(-1)
        B["before"] = _pca_on(bef, search, 8); B["after"] = _pca_on(aft, search, 8)
        B["change"] = np.hstack([_pca_on(aft - bef, search, 8), cos, (1 - cos).max(1, keepdims=True)]).astype(np.float32)
        B["subtask"] = np.stack([(meta["task"] == t).astype(np.float32) for t in ("grasp", "move", "put", "place", "open", "close", "pick", "lift")], 1)
    if "crop_raw" in raw:
        E = raw["crop_raw"]; B["crop"] = np.hstack([_pca_on(E[:, :1152], search, 16), E[:, 1152:]]).astype(np.float32)
    os.makedirs(CACHE, exist_ok=True); os.makedirs(SEALED, exist_ok=True)
    _, mk = splits.masks(ds, meta["group"]); seal = mk["sealed"]; keep = ~seal
    remap = np.full(len(seal), -1); remap[keep] = np.arange(keep.sum())
    def cut(m, sel):
        o = {k: v[sel] for k, v in m.items()}
        if "next_row" in o: o["next_row"] = np.where(o["next_row"] >= 0, remap[np.maximum(o["next_row"], 0)], -1)   # sealed rows unreachable
        return o
    np.savez_compressed(cache_path(ds), **cut(meta, keep), **{f"B_{k}": np.asarray(v, np.float32)[keep] for k, v in B.items()})
    sp = f"{SEALED}/{ds.replace(':', '_')}.npz"
    if not os.path.exists(sp):                                                 # sealed copy written once, then only hashed
        np.savez_compressed(sp, **{k: v[seal] for k, v in meta.items() if k != "next_row"}, **{f"B_{k}": np.asarray(v, np.float32)[seal] for k, v in B.items()})
        man = json.load(open(SEALED_MAN)) if os.path.exists(SEALED_MAN) else {}
        man[ds] = dict(file=sp, sha256=sha_file(sp), rows=int(seal.sum()), failures=int(meta["y"][seal].sum())); json.dump(man, open(SEALED_MAN, "w"), indent=1)
    print(ds, "rows", int(keep.sum()), "failures", int(meta["y"][keep].sum()), "| sealed", int(seal.sum()), "| blocks", {k: v.shape[1] for k, v in B.items()}, flush=True)

if __name__ == "__main__":
    if sys.argv[1] == "build":
        for ds in (sys.argv[2:] or datasets()): build(ds)
