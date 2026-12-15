# layers.py — Goal 05: layered checks on REASSEMBLE (host). Design + selection rules locked in DECISIONS.md (2026-12-06, goal05).
# usage: layers.py dev            -> outer 5-fold (by part) evaluation of all candidates on the dev pool, picks the final
#        layers.py test <variant> -> ONE locked-test run of the final variant (marker-file guard)
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, numpy as np
exec(open("experiments/goal04/g4lib.py").read())
G3 = next(l["cfg"] for l in json.load(open(OUT + "/item4.json")) if l["round"] == "G3")
FR = (0.25, 0.5, 0.75, 1.0)

# ---- v2 channels aligned by id: pose(0-6: x y z qw qx qy qz), joint positions (7-13); post window F T grip pose
S2 = np.full((len(M), 128, 14), np.nan, np.float32); PO = np.full((len(M), 16, 15), np.nan, np.float32); PV = np.zeros(len(M), bool)
idpos = pd.Series(np.arange(len(M)), index=M.id)
for p in sorted(glob.glob(ROOT + "/seq2/*.csv")):
    try: m = pd.read_csv(p)
    except pd.errors.EmptyDataError: continue
    if not len(m): continue
    z = np.load(p[:-4] + ".npz"); r = idpos[(m.file + "/" + m.seg.astype(str)).to_numpy()].to_numpy()
    S2[r], PO[r], PV[r] = z["seq2"], z["post"], m.post_valid.to_numpy()
if os.environ.get("G5_SMOKE"): S2 = np.nan_to_num(S2); PO = np.nan_to_num(PO)
assert not np.isnan(S2).any(), "v2 extraction incomplete"
DUR = M.dur.to_numpy()

# ---- layer features
def o_feats(rows):
    s, s2, po = SEQ[rows], S2[rows], PO[rows]; grip = s[:, :, 6] + s[:, :, 7]
    Fn, Tn = np.linalg.norm(s[:, :, 0:3], axis=2), np.linalg.norm(s[:, :, 3:6], axis=2); z = s2[:, :, 2]
    sp = np.linalg.norm(s2[:, -1, 0:3] - s2[:, -4, 0:3], axis=1) / (3 * DUR[rows] / 127)
    f = [grip[:, -13:].mean(1), grip[:, -1] - grip[:, -32], Fn[:, -13:].mean(1), Tn[:, -13:].mean(1), s[:, -13:, 2].mean(1),
         z[:, -1] - z[:, 0], z[:, -1] - z[:, -32], sp]
    pv = PV[rows]; post = [np.linalg.norm(po[:, :, 0:3], axis=2).mean(1), (po[:, :, 6] + po[:, :, 7]).mean(1), po[:, -1, 10] - po[:, 0, 10]]
    f += [np.where(pv, x, np.nan) for x in post]
    return np.stack(f, 1)

def r_feats(rows, frac):
    n = max(2, int(round(128 * frac))); s, s2 = SEQ[rows][:, :n], S2[rows][:, :n]; grip = s[:, :, 6] + s[:, :, 7]
    up = [np.linalg.norm(s[:, :, 0:3], axis=2).max(1), np.linalg.norm(s[:, :, 3:6], axis=2).max(1), grip.max(1)]
    up += [np.abs(s[:, :, 8 + j]).max(1) for j in range(7)] + [s2[:, :, 7 + j].max(1) for j in range(7)]
    lo = [grip.min(1)] + [s2[:, :, 7 + j].min(1) for j in range(7)]
    return np.stack(up, 1), np.stack(lo, 1)

def robust(x):
    med = np.nanmedian(x, 0); mad = np.nanmedian(np.abs(x - med), 0)
    return med, 1.4826 * mad + 1e-3 * np.abs(med) + 1e-6

def o_score(fit_rows, rows):
    good = fit_rows[Y[fit_rows] == 0]; Xg, X = o_feats(good), o_feats(rows); out = np.zeros(len(rows))
    for v in set(VERB[rows]):
        g = Xg[VERB[good] == v] if (VERB[good] == v).sum() >= 20 else Xg
        med, sc = robust(g); m = VERB[rows] == v; zz = np.abs((X[m] - med) / sc)
        out[m] = np.nanmax(np.where(np.isnan(zz), 0, zz), 1)
    return out

def r_score(fit_rows, rows, frac):
    good = fit_rows[Y[fit_rows] == 0]; (ug, lg), (u, l) = r_feats(good, frac), r_feats(rows, frac)
    (mu, su), (ml, sl) = robust(ug), robust(lg)
    z = np.hstack([(u - mu) / su, (ml - l) / sl])
    if frac == 1.0:  # action timeout, per verb
        d = np.zeros(len(rows))
        for v in set(VERB[rows]):
            gd = DUR[good][VERB[good] == v] if (VERB[good] == v).sum() >= 20 else DUR[good]
            med, sc = robust(gd[:, None]); m = VERB[rows] == v; d[m] = (DUR[rows][m] - med[0]) / sc[0]
        z = np.hstack([z, d[:, None]])
    return z.max(1)

# ---- per split (fit rows A -> score rows B): inner (out-of-fold, GroupKFold 3 by part) scores on A, plain scores on B
def layer_scores(A, B, fracs):
    out = {}
    def inner(fn):
        sc = np.zeros(len(A))
        for a, b in GroupKFold(3).split(A, Y[A], OBJ[A]): sc[b] = fn(A[a], A[b])
        return sc
    for f in fracs:
        out[("L", f)] = (inner_oof(G3, f, A), fit_pred(G3, f, A, B))
        out[("R", f)] = (inner(lambda a, b: r_score(a, b, f)), r_score(A, B, f))
    out[("O", 1.0)] = (inner(o_score), o_score(A, B))
    return out

VARIANTS = {"L": [("L", 1.0)], "L+O": [("L", 1.0), ("O", 1.0)], "L+R": [("L", 1.0), ("R", 1.0)],
            "L+O+R": [("L", 1.0), ("O", 1.0), ("R", 1.0)],
            "L+O+R+cp": [("L", f) for f in FR] + [("R", f) for f in FR] + [("O", 1.0)]}

def pct(ref_good, x):
    r = np.sort(ref_good); return np.searchsorted(r, x, side="left") / len(r)

def chain_eval(flags, rows):
    """flags: dict layer_key -> bool array over rows (any-fire per check). Returns per failed step whether caught at/after."""
    anyf = np.zeros(len(rows), bool)
    for v in flags.values(): anyf |= v
    ch, sg, y = CHAIN[rows], SEGI[rows], Y[rows]; caught, early, fa = {}, {}, []
    for c in np.unique(ch):
        m = np.where(ch == c)[0]; m = m[np.argsort(sg[m])]
        for k in range(len(m)):
            if y[m[k]] == 1: caught[m[k]] = bool(anyf[m[k:]].any())
        if y[m].sum() == 0: fa.append(bool(anyf[m].any()))
    return anyf, caught, np.array(fa)

def fuse(sc, A, B, keys, targets=FA_TARGETS):
    """percentile-fuse inner A scores, choose q per job-FA target on A chains, apply to B. Returns flags per target."""
    pa = {k: pct(sc[k][0][Y[A] == 0], sc[k][0]) for k in keys}; pb = {k: pct(sc[k][0][Y[A] == 0], sc[k][1]) for k in keys}
    fa_ = np.max([pa[k] for k in keys], 0); res = {}
    # job false alarm at cut q = share of all-good chains whose max fused score > q -> order statistic of chain maxima
    ch = CHAIN[A]; cm = np.array([fa_[ch == c].max() for c in np.unique(ch) if Y[A][ch == c].sum() == 0]); cs = np.sort(cm)
    for t in targets:
        k = int(np.ceil(len(cs) * (1 - t))) - 1; q = float(cs[max(k, 0)])  # smallest q with mean(cm > q) <= t
        assert (cm > q).mean() <= t + 1e-12
        res[t] = dict(q=q, flags={k_: pb[k_] > q for k_ in keys})
    return res

def summarize(fl, rows):
    anyf, caught, fch = chain_eval(fl, rows); y = Y[rows]; pl = VERB[rows] == "place"
    cvec = np.array(list(caught.values())); idx = np.array(list(caught.keys()))
    early = np.zeros(len(rows), bool)
    for k, v in fl.items():
        if k[1] <= 0.5: early |= v
    out = dict(job_catch=float(cvec.mean()), job_caught=f"{int(cvec.sum())}/{len(cvec)}", job_ci=boot_chain(fl, rows),
               job_fa=float(fch.mean()), job_fa_n=f"{int(fch.sum())}/{len(fch)}",
               step_catch=float(anyf[y == 1].mean()), step_caught=f"{int(anyf[y==1].sum())}/{int(y.sum())}", step_ci=boot_rate(anyf[y == 1]),
               step_fa=float(anyf[y == 0].mean()), step_fa_n=f"{int(anyf[y==0].sum())}/{int((y==0).sum())}",
               place_step=f"{int(anyf[(y==1)&pl].sum())}/{int(((y==1)&pl).sum())}",
               place_job=f"{int(sum(caught[i] for i in idx if pl[i]))}/{int(sum(pl[i] for i in idx))}",
               early=f"{int(early[y==1].sum())}/{int(y.sum())}", early_fa=f"{int(early[y==0].sum())}/{int((y==0).sum())}",
               by_layer_step_catch={("%s@%g" % k): f"{int(v[y==1].sum())}/{int(y.sum())}" for k, v in fl.items()},
               by_layer_step_fa={("%s@%g" % k): f"{int(v[y==0].sum())}/{int((y==0).sum())}" for k, v in fl.items()})
    return out

def boot_chain(fl, rows, n=1000):
    anyf, _, _ = chain_eval(fl, rows); ch = CHAIN[rows]; u = np.unique(ch); by = {c: np.where(ch == c)[0] for c in u}
    r = np.random.default_rng(0); res = []
    pre = {}
    for c in u:
        m = by[c]; m = m[np.argsort(SEGI[rows][m])]; yy = Y[rows][m]; ff = anyf[m]
        pre[c] = [bool(ff[k:].any()) for k in range(len(m)) if yy[k] == 1]
    for _ in range(n):
        cs = [x for c in r.choice(u, len(u)) for x in pre[c]]; res.append(np.mean(cs) if cs else np.nan)
    return [float(np.nanquantile(res, .025)), float(np.nanquantile(res, .975))]

if sys.argv[1] == "dev":
    t0 = time.time(); allB = {v: {t: {} for t in FA_TARGETS} for v in VARIANTS}; rows_all = []
    for fi, (a, b) in enumerate(GroupKFold(5).split(dev, Y[dev], OBJ[dev])):
        A, B = dev[a], dev[b]; sc = layer_scores(A, B, FR); rows_all.append(B)
        for v, keys in VARIANTS.items():
            fz = fuse(sc, A, B, keys)
            for t in FA_TARGETS:
                for k in keys: allB[v][t].setdefault(k, []).append(fz[t]["flags"][k])
        print(f"fold {fi} done {time.time()-t0:.0f}s", flush=True)
    R = np.concatenate(rows_all); res = {}
    for v in VARIANTS:
        res[v] = {str(t): summarize({k: np.concatenate(x) for k, x in allB[v][t].items()}, R) for t in FA_TARGETS}
        print(v, {t: (res[v][t]["job_caught"], res[v][t]["job_fa_n"], res[v][t]["step_caught"], res[v][t]["place_job"], res[v][t]["early"]) for t in res[v]}, flush=True)
    best = max(VARIANTS, key=lambda v: (res[v]["0.05"]["job_catch"], -len(VARIANTS[v])))
    res["final"] = best; print("FINAL (dev rule):", best, flush=True)
    json.dump(res, open(OUT + "/g5_dev.json", "w"), indent=1, default=float)

if sys.argv[1] == "test":
    v = sys.argv[2]; dv = json.load(open(OUT + "/g5_dev.json")); assert v == dv["final"], "only the dev-selected final may run"
    marker = OUT + f"/LOCKED_RUN_g5_{v}.done"; assert not os.path.exists(marker), "already ran on the locked test"
    open(marker, "w").write(time.ctime())
    keys = VARIANTS[v]; sc = layer_scores(dev, tst, sorted({k[1] for k in keys}))
    fz = fuse(sc, dev, tst, keys); res = dict(variant=v)
    for t in FA_TARGETS:
        res[str(t)] = dict(q=fz[t]["q"], **summarize(fz[t]["flags"], tst))
        r_ = res[str(t)]; print(t, r_["job_caught"], r_["job_ci"], r_["job_fa_n"], "| step", r_["step_caught"], r_["step_fa_n"], "| place", r_["place_job"], "| early", r_["early"], flush=True)
    # per-failure decomposition: which layers fired on each failed step and its later steps (5% target)
    fl = fz[0.05]["flags"]; dec = []
    for i, row in enumerate(tst):
        if Y[row] == 1: dec.append(dict(id=M.id[row], verb=VERB[row], fired=[("%s@%g" % k) for k in keys if fl[k][i]]))
    res["decomposition_5pct"] = dec
    np.savez(OUT + f"/g5_test_scores_{v}.npz", **{("%s@%g" % k): np.stack(sc[k][1]) for k in keys})
    json.dump(res, open(OUT + f"/g5_test_{v}.json", "w"), indent=1, default=float)
