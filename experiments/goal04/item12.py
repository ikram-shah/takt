# item12.py — Goal 04 items 1+2: R9 operating curve and multi-step catch on the locked test.
# No new locked-test run: uses the R9 test scores from the single Goal 02 run (experiments/evidence/locked_test_segments.json).
# All cuts are set on the dev pool only. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import json, sys, numpy as np
exec(open("experiments/goal04/g4lib.py").read())
R9 = dict(groups=["ft", "grip", "joint"], dur=True)
FRACS = (0.25, 0.5, 0.75, 1.0)
res = {}

# 0. reproduction check on the host (dev only): Colab gave catch 0.5418 / FA 0.0546 / AUROC 0.9326 for R9 (whole action)
v, oof_outer, _ = validate(R9, 1.0, inner_fa=0.03); res["repro_R9_val"] = v; print("repro R9 val", short(v), flush=True)

# 1. cuts from the final-model inner OOF on the whole dev pool (what Goal 02 used), per checkpoint
rows = json.load(open("experiments/evidence/locked_test_segments.json"))
tid = [r["id"] for r in rows]; idx = pd.Series(np.arange(len(M)), index=M.id)[tid].to_numpy()
yt = np.array([r["fail"] for r in rows]); S = {f: np.array([r[k] for r in rows]) for f, k in zip(FRACS, ("s25", "s50", "s75", "s100"))}
assert (Y[idx] == yt).all()
IO = {f: inner_oof(R9, f, dev) for f in FRACS}
np.savez(OUT + "/r9_inner_oof.npz", **{str(f): IO[f] for f in FRACS})
thr = {f: {fa: thr_at(IO[f][Y[dev] == 0], fa) for fa in FA_TARGETS} for f in FRACS}
res["cut_check"] = dict(colab_cut_at_3pct_whole=0.8120, mac_cut_at_3pct_whole=thr_at(IO[1.0][Y[dev] == 0], 0.03))
print("cut check", short(res["cut_check"]), flush=True)

def rate(flags, y):
    c = flags[y == 1]; s = flags[y == 0]
    return dict(catch=float(c.mean()), catch_ci=boot_rate(c), caught=f"{int(c.sum())}/{len(c)}",
                fa=float(s.mean()), fa_ci=boot_rate(s), fa_n=f"{int(s.sum())}/{len(s)}")

# item 1: operating curve (cut fixed on dev for each target false-alarm rate)
res["curve"] = {str(f): {str(fa): dict(cut=thr[f][fa], **rate(S[f] > thr[f][fa], yt)) for fa in FA_TARGETS} for f in FRACS}
# descriptive only (uses test labels for the cut): best catch with realised test FA <= target
def roc_point(s, y, fa):
    best = 0.0
    for t in np.unique(s):
        fl = s > t
        if fl[y == 0].mean() <= fa: best = max(best, fl[y == 1].mean())
    return float(best)
res["roc_descriptive"] = {str(f): {str(fa): roc_point(S[f], yt, fa) for fa in FA_TARGETS} for f in FRACS}
res["auroc"] = {str(f): float(roc_auc_score(yt, S[f])) for f in FRACS}
for fa in FA_TARGETS:
    w = res["curve"]["1.0"][str(fa)]; e = res["curve"]["0.5"][str(fa)]
    print(f"target {fa:.0%}: whole {w['caught']} ({w['catch']:.2f}) FA {w['fa_n']} | early {e['caught']} FA {e['fa_n']}", flush=True)

# item 2: multi-step catch. Unit = failed step; caught if a check at that step OR a later step of the same chain
# (same recording, same part, until the operator moves to another part) flags. False alarm = all-success chain with a flag.
def chains_eval(flags_by_row, rows_idx):
    ch = CHAIN[rows_idx]; sg = SEGI[rows_idx]; y = Y[rows_idx]; caught = []; fa_chain = []; per_chain = {}
    for c in np.unique(ch):
        m = np.where(ch == c)[0]; m = m[np.argsort(sg[m])]
        fl = flags_by_row[m]; yy = y[m]
        for k in range(len(m)):
            if yy[k] == 1: caught.append(bool(fl[k:].any()))
        if yy.sum() == 0: fa_chain.append(bool(fl.any()))
        per_chain[int(c)] = (len(m), int(yy.sum()))
    caught, fa_chain = np.array(caught), np.array(fa_chain)
    return caught, fa_chain, per_chain

def boot_cluster(rows_idx, flags, n=2000):
    """CI by resampling whole chains"""
    ch = CHAIN[rows_idx]; u = np.unique(ch); r = np.random.default_rng(0); out_c, out_f = [], []
    by = {c: np.where(ch == c)[0] for c in u}
    for _ in range(n):
        pick = r.choice(u, len(u)); cs, fs = [], []
        for c in pick:
            m = by[c]; m = m[np.argsort(SEGI[rows_idx][m])]; fl = flags[m]; yy = Y[rows_idx][m]
            cs += [bool(fl[k:].any()) for k in range(len(m)) if yy[k] == 1]
            if yy.sum() == 0: fs.append(bool(fl.any()))
        out_c.append(np.mean(cs) if cs else np.nan); out_f.append(np.mean(fs) if fs else np.nan)
    return tuple(np.nanquantile(out_c, [0.025, 0.975])), tuple(np.nanquantile(out_f, [0.025, 0.975]))

dev_chain_n = len(np.unique(CHAIN[dev])); tst_chains = np.unique(CHAIN[idx])
res["chains"] = dict(dev_chains=dev_chain_n, test_chains=int(len(tst_chains)),
                     test_chain_len=dict(zip(*[a.tolist() for a in np.unique(np.bincount(CHAIN[idx])[tst_chains], return_counts=True)])),
                     test_all_success_chains=int(sum(Y[idx][CHAIN[idx] == c].sum() == 0 for c in tst_chains)))
ms = {}
for fa in FA_TARGETS:
    # (a) per-step cut (same as item 1, end-of-step check)
    fl_step = S[1.0] > thr[1.0][fa]
    c_a, f_a, _ = chains_eval(fl_step, idx); ci_a = boot_cluster(idx, fl_step)
    # (b) cut chosen on dev so that dev CHAIN-level false alarms <= target (inner OOF, whole dev pool)
    oof = IO[1.0]; cands = np.unique(np.quantile(oof[Y[dev] == 0], np.linspace(0.80, 0.9999, 400)))
    tb = None
    for t in cands:
        _, fch, _ = chains_eval(oof > t, dev)
        if fch.mean() <= fa: tb = float(t); break
    tb = tb if tb is not None else float(oof.max())
    fl_b = S[1.0] > tb; c_b, f_b, _ = chains_eval(fl_b, idx); ci_b = boot_cluster(idx, fl_b)
    # (c) as (b) but also checking at 25/50/75% inside each step (any checkpoint), cuts per checkpoint at the same dev quantile
    q = float((IO[1.0][Y[dev] == 0] <= tb).mean())
    fl_c = np.zeros(len(idx), bool)
    for f in FRACS: fl_c |= S[f] > float(np.quantile(IO[f][Y[dev] == 0], q))
    c_c, f_c, _ = chains_eval(fl_c, idx); ci_c = boot_cluster(idx, fl_c)
    ms[str(fa)] = dict(
        per_step=dict(cut=thr[1.0][fa], step_catch=float(fl_step[yt == 1].mean()), step_fa=float(fl_step[yt == 0].mean()),
                      multi_catch=float(c_a.mean()), multi_caught=f"{int(c_a.sum())}/{len(c_a)}", multi_ci=ci_a[0],
                      chain_fa=float(f_a.mean()), chain_fa_n=f"{int(f_a.sum())}/{len(f_a)}", chain_fa_ci=ci_a[1]),
        chain_calibrated=dict(cut=tb, step_catch=float(fl_b[yt == 1].mean()), step_fa=float(fl_b[yt == 0].mean()),
                              multi_catch=float(c_b.mean()), multi_caught=f"{int(c_b.sum())}/{len(c_b)}", multi_ci=ci_b[0],
                              chain_fa=float(f_b.mean()), chain_fa_n=f"{int(f_b.sum())}/{len(f_b)}", chain_fa_ci=ci_b[1]),
        chain_calibrated_any_checkpoint=dict(dev_quantile=q, multi_catch=float(c_c.mean()), multi_caught=f"{int(c_c.sum())}/{len(c_c)}",
                              multi_ci=ci_c[0], chain_fa=float(f_c.mean()), chain_fa_n=f"{int(f_c.sum())}/{len(f_c)}", chain_fa_ci=ci_c[1]))
    print(f"target {fa:.0%}: per-step multi {ms[str(fa)]['per_step']['multi_caught']} chainFA {ms[str(fa)]['per_step']['chain_fa_n']} | "
          f"chain-cal multi {ms[str(fa)]['chain_calibrated']['multi_caught']} chainFA {ms[str(fa)]['chain_calibrated']['chain_fa_n']} | "
          f"+checkpoints {ms[str(fa)]['chain_calibrated_any_checkpoint']['multi_caught']} chainFA {ms[str(fa)]['chain_calibrated_any_checkpoint']['chain_fa_n']}", flush=True)
res["multistep"] = ms
json.dump(res, open(OUT + "/item12.json", "w"), indent=1, default=lambda v: float(v) if np.isscalar(v) else [float(x) for x in v])
print("saved", OUT + "/item12.json")
