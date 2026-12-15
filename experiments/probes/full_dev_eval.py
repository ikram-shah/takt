# full_dev_eval.py — full DEV-pool test of the probe winner as a loop-style layer: r2's L layer + a "P" layer
# (gripper position change in the 1 s after the step), max-fused by percentile, chain-level cut at 1/3/5/10% job FA.
# Same protocol as goal06 loop.eval_R (outer GroupKFold 5 by part; inner GroupKFold 3 for the training-fold scores).
# Exam safety: v2 files of the official test sessions are never opened. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import glob, json, os, sys
import numpy as np, pandas as pd
from sklearn.model_selection import GroupKFold
sys.path.insert(0, os.path.dirname(__file__))
from probe_lib import M, Y, VERB, OBJ, CHAIN, SEGI, R2, fit_pred, inner_oof, pct, chain_caught, TEST_SESSIONS, dev

# ---- the feature, for every dev segment, from the goal05 v2 post-step window (16 samples, grip = cols 6+7) ----
idx = pd.Series(np.arange(len(M)), index=M.id); PG = np.full(len(M), np.nan); PVAL = np.zeros(len(M), bool)
for p in sorted(glob.glob("runs/g4/seq2/*.csv")):
    if os.path.basename(p)[:-4] in TEST_SESSIONS: continue          # exam sessions: never opened
    m = pd.read_csv(p)
    if not len(m): continue
    ids = (m.file + "/" + m.seg.astype(str)).to_numpy(); keep = np.isin(ids, idx.index)
    if not keep.any(): continue
    po = np.load(p[:-4] + ".npz")["post"][keep]; r = idx[ids[keep]].to_numpy()
    g = po[:, :, 6] + po[:, :, 7]; PG[r] = g[:, -1] - g[:, 0]; PVAL[r] = m.post_valid.to_numpy()[keep]
PG = np.where(PVAL, PG, np.nan)
print("post grip change available:", int((~np.isnan(PG)).sum()), "of", len(M), flush=True)

# agreement with the raw-stream feature from the probe extraction (sanity check)
raw = {}
for p in glob.glob("runs/probes/feat/*.npz"):
    d = np.load(p); raw.update({str(s): float(d["grip"][i, 19]) for i, s in enumerate(d["ids"])})
both = [(PG[idx[s]], v) for s, v in raw.items() if s in idx.index and not np.isnan(PG[idx[s]]) and not np.isnan(v)]
a, b = np.array(both).T; print("v2 vs raw feature: n =", len(a), "corr =", round(float(np.corrcoef(a, b)[0, 1]), 3), flush=True)

def robust(x):
    med = np.nanmedian(x); mad = np.nanmedian(np.abs(x - med)); return med, 1.4826 * mad + 1e-6

def p_score(fit_rows, rows):
    """|z| of the post-step gripper position change vs good runs of the same verb (fit rows only); NaN -> 0"""
    good = fit_rows[Y[fit_rows] == 0]; out = np.zeros(len(rows))
    for v in set(VERB[rows]):
        g = PG[good][VERB[good] == v]
        if np.sum(~np.isnan(g)) < 20: g = PG[good]
        med, sc = robust(g); m = VERB[rows] == v; z = np.abs((PG[rows][m] - med) / sc); out[m] = np.nan_to_num(z, nan=0.0)
    return out

def inner(fn, A):
    s = np.zeros(len(A))
    for a, b in GroupKFold(3).split(A, Y[A], OBJ[A]): s[b] = fn(A[a], A[b])
    return s

def evaluate(layers):
    flags = {t: np.zeros(len(M), bool) for t in (0.01, 0.03, 0.05, 0.10)}
    for a, b in GroupKFold(5).split(dev, Y[dev], OBJ[dev]):
        A, B = dev[a], dev[b]; good = Y[A] == 0; pa, pb = [], []
        if "L" in layers:
            sa, sb = inner_oof(R2, A), fit_pred(R2, A, B); pa.append(pct(sa[good], sa)); pb.append(pct(sa[good], sb))
        if "P" in layers:
            sa, sb = inner(p_score, A), p_score(A, B); pa.append(pct(sa[good], sa)); pb.append(pct(sa[good], sb))
        fa_, fb = np.max(pa, 0), np.max(pb, 0); ch = CHAIN[A]
        cm = np.sort([fa_[ch == c].max() for c in np.unique(ch) if Y[A][ch == c].sum() == 0])
        for t in flags:
            q = float(cm[max(int(np.ceil(len(cm) * (1 - t))) - 1, 0)]); flags[t][B] = fb > q
    res = {}
    for t, f in flags.items():
        caught, fa = chain_caught(f); fl = list(caught)
        pl = [i for i in fl if VERB[i] == "place"]; fi = [i for i in fl if SEGI[i] == SEGI[CHAIN == CHAIN[i]].min()]
        res[str(t)] = dict(caught=f"{sum(caught.values())}/{len(caught)}", good_chains_flagged=f"{int(fa.sum())}/{len(fa)}",
                           place=f"{sum(caught[i] for i in pl)}/{len(pl)}", first_step=f"{sum(caught[i] for i in fi)}/{len(fi)}")
    return res

out = {"feature": "post-step gripper position change (goal05 v2 post window, last - first)",
       "L (r2 alone)": evaluate(["L"]), "L+P": evaluate(["L", "P"]), "P alone": evaluate(["P"])}
print(json.dumps(out, indent=1))
json.dump(out, open("runs/probes/full_dev_eval.json", "w"), indent=1)
