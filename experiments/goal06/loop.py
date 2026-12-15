# loop.py <round> — Goal 06 learn-improve loop, one round on DEV only (protocol locked in DECISIONS.md, goal06).
# Round config: experiments/goal06/rounds/<round>.json. Exam data (EXAM.md) is never loaded here: REASSEMBLE uses the dev pool,
# Handover uses Toyota HSR only. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, math
_argv = sys.argv; sys.argv = ["layers.py", "none"]; exec(open("experiments/goal05/layers.py").read()); sys.argv = _argv
from sklearn.model_selection import KFold
RN = sys.argv[1]; CFG = json.load(open(f"experiments/goal06/rounds/{RN}.json"))
G6 = ROOT + "/g6"; os.makedirs(G6, exist_ok=True); T5 = 0.05

# ---------------- REASSEMBLE dev ----------------
def eval_R(c):
    global G3
    G3 = c["model"]; keys = [tuple(k) for k in c["layers"]]; fr = sorted({k[1] for k in keys})
    oV = c.get("o_verbs"); flags = {t: np.zeros(len(M), bool) for t in FA_TARGETS}; fused = np.full(len(M), np.nan); per_layer = {}
    for a, b in GroupKFold(5).split(dev, Y[dev], OBJ[dev]):
        A, B = dev[a], dev[b]; sc = layer_scores(A, B, [f for f in fr if any(k[0] in ("L", "R", "O") and k[1] == f for k in keys)] or [1.0])
        if ("P", 1.0) in keys:   # post-exam r6: probe layer (experiments/probes/p_layer.py), non-learned
            sys.path.insert(0, "experiments/probes"); from p_layer import p_score
            ip = np.zeros(len(A))
            for ia, ib in GroupKFold(3).split(A, Y[A], OBJ[A]): ip[ib] = p_score(A[ia], A[ib], PO, PV, Y, VERB)
            sc[("P", 1.0)] = (ip, p_score(A, B, PO, PV, Y, VERB))
        if ("PL", 1.0) in keys:  # post-exam r8: place-only layer (experiments/goal06/place_layer.py), non-learned
            sys.path.insert(0, "experiments/goal06"); from place_layer import pl_score
            ip = np.zeros(len(A))
            for ia, ib in GroupKFold(3).split(A, Y[A], OBJ[A]): ip[ib] = pl_score(A[ia], A[ib], SEQ, PO, PV, Y, VERB)
            sc[("PL", 1.0)] = (ip, pl_score(A, B, SEQ, PO, PV, Y, VERB))
        if oV and ("O", 1.0) in keys:   # outcome check only for the listed verbs (others: never fires)
            ia, ib = ~np.isin(VERB[A], oV), ~np.isin(VERB[B], oV); o0, o1 = sc[("O", 1.0)]
            sc[("O", 1.0)] = (np.where(ia, -1e9, o0), np.where(ib, -1e9, o1))
        good = Y[A] == 0
        if c.get("pct_by_verb"):   # rank each score among good runs of the same verb (training folds)
            pa, pb = {}, {}
            for k in keys:
                pa[k], pb[k] = np.zeros(len(A)), np.zeros(len(B))
                for v in set(VERB[A]) | set(VERB[B]):
                    ref = sc[k][0][good & (VERB[A] == v)]
                    if len(ref) < 20: ref = sc[k][0][good]
                    ma, mb = VERB[A] == v, VERB[B] == v; pa[k][ma] = pct(ref, sc[k][0][ma]); pb[k][mb] = pct(ref, sc[k][1][mb])
        else:
            pa = {k: pct(sc[k][0][good], sc[k][0]) for k in keys}; pb = {k: pct(sc[k][0][good], sc[k][1]) for k in keys}
        fa_, fb = np.max([pa[k] for k in keys], 0), np.max([pb[k] for k in keys], 0); fused[B] = fb
        for k in keys: per_layer.setdefault(k, np.full(len(M), np.nan))[B] = pb[k]
        ch = CHAIN[A]; cm = np.sort([fa_[ch == cc].max() for cc in np.unique(ch) if Y[A][ch == cc].sum() == 0])
        for t in FA_TARGETS:
            ti = t * c.get("cut_margin", 1.0)   # goal06 r5: calibrate on training chains at a fraction of the target
            q = float(cm[max(int(np.ceil(len(cm) * (1 - ti))) - 1, 0)]); flags[t][B] = fb > q
    return flags, fused, per_layer

def job_R(fl):
    _, caught, fch = chain_eval({"x": fl[dev]}, dev)   # caught is keyed by position within dev -> map to global rows
    pos = np.array(sorted(caught)); return np.array([caught[i] for i in pos]), dev[pos], fch

# ---------------- Handover HSR dev ----------------
Hs = {s: np.load(f"{ROOT}/handover/{s}.npz") for s in ("train", "val", "test")}
Js = {s: np.load(f"{ROOT}/handover2/{s}.npz", allow_pickle=True) for s in ("train", "val", "test")}
hx, hd, ht, hy, hn, hj = [], [], [], [], [], []
for s in ("train", "val", "test"):
    z = Hs[s]; m = z["robot"] == "Toyota HSR"; jm = dict(zip(Js[s]["names"], Js[s]["X"]))
    hx.append(z["X"][m]); hd.append(z["dur"][m]); ht.append(z["task"][m]); hy.append(z["outcome"][m] != 0)
    hn += [f"{s}/{n}" for n in z["names"][m]]; hj += [jm[n] for n in z["names"][m]]
HX, HD, HT, HY, HN, HJ = np.concatenate(hx), np.concatenate(hd), np.concatenate(ht).astype(str), np.concatenate(hy), np.array(hn), np.stack(hj).astype(np.float32)
exam_h = set(open("experiments/EXAM.md").read().split("## Handover Kinova Gen3 trials")[1].split("```")[1].split())
assert not (set(HN) & exam_h), "exam trial in dev"
NJ = HJ.shape[2] // 2

def h_feats(idx, groups):
    s = np.zeros((len(idx), 128, 22), np.float32); s[:, :, :6] = HX[idx]; cols = []
    for v in series(s, ["ft"]).values(): cols += stats_of(v)
    if "joint" in groups:
        for j in range(HJ.shape[2]): cols += stats_of(HJ[idx][:, :, j])
    if "quarters" in groups:   # post-exam r9: F/T stats per quarter of the trial (localise release / pull events)
        Fn, Tn = np.linalg.norm(HX[idx][:, :, 0:3], axis=2), np.linalg.norm(HX[idx][:, :, 3:6], axis=2)
        for q in range(4):
            sl = slice(32 * q, 32 * (q + 1))
            for v in (Fn[:, sl], Tn[:, sl], HX[idx][:, sl, 2]): cols += [v.mean(1), v.max(1), v.std(1), np.abs(np.diff(v, axis=1)).max(1)]
    task = np.stack([(HT[idx] == t).astype(float) for t in ("human to robot handover", "robot to human handover")], 1)
    return np.hstack([np.stack(cols, 1), task, HD[idx][:, None]])

FTg = dict(groups=["ft"], dur=True)
_gm = None
def transfer_scores(idx):
    global _gm
    if _gm is None: _gm = gbm().fit(build_X(FTg, 1.0, dev), Y[dev])
    s = np.zeros((len(idx), 128, 22), np.float32); s[:, :, :6] = HX[idx]; cols = []
    for v in series(s, ["ft"]).values(): cols += stats_of(v)
    vb = np.stack([((HT[idx] == "human to robot handover") & (v == "pick")) | ((HT[idx] == "robot to human handover") & (v == "place")) for v in VERBS], 1)
    return _gm.predict_proba(np.hstack([np.stack(cols, 1), vb, HD[idx][:, None]]))[:, 1]

def h_model_scores(c, A, B):
    """returns (calibration scores for A's good runs = out-of-fold, scores for B)"""
    if c["model"] == "transfer": return transfer_scores(A), transfer_scores(B)
    g = c.get("groups", ["ft"])
    def fitp(a, b): return gbm().fit(h_feats(a, g), HY[a]).predict_proba(h_feats(b, g))[:, 1]
    oof = np.zeros(len(A))
    for a, b in KFold(3, shuffle=True, random_state=0).split(A): oof[b] = fitp(A[a], A[b])
    return oof, fitp(A, B)

def eval_H(c):
    flags = {t: np.zeros(len(HY), bool) for t in FA_TARGETS}; fused = np.full(len(HY), np.nan)
    for a, b in KFold(5, shuffle=True, random_state=0).split(HY):
        ca, sb = h_model_scores(c, a, b); good = ~HY[a]; cal = ca[good]
        pb = pct(cal, sb); pc = np.array([(np.delete(cal, i) < cal[i]).mean() for i in range(len(cal))]); fused[b] = pb
        for t in FA_TARGETS:
            k = min(len(pc), math.ceil((len(pc) + 1) * (1 - t))); q = np.sort(pc)[k - 1]; flags[t][b] = pb > q
    return flags, fused

# ---------------- run ----------------
t0 = time.time()
fR, uR, layR = eval_R(CFG["R"]); fH, uH = eval_H(CFG["H"])
res = dict(round=RN, hypothesis=CFG["hypothesis"], change=CFG["change"], targets={})
for t in FA_TARGETS:
    cR, iR, fchR = job_R(fR[t]); stepR = fR[t][dev]
    cH = fH[t][HY]; faH = fH[t][~HY]
    res["targets"][str(t)] = dict(
        R_job=f"{int(cR.sum())}/{len(cR)}", R_job_fa=f"{int(fchR.sum())}/{len(fchR)}", R_step=f"{int(stepR[Y[dev]==1].sum())}/{int(Y[dev].sum())}",
        R_step_fa=f"{int(stepR[Y[dev]==0].sum())}/{int((Y[dev]==0).sum())}",
        R_place=f"{int(sum(c for c, i in zip(cR, iR) if VERB[i] == 'place'))}/{int(sum(VERB[i] == 'place' for i in iR))}",
        H_job=f"{int(cH.sum())}/{len(cH)}", H_job_fa=f"{int(faH.sum())}/{len(faH)}",
        pooled=float((cR.sum() + cH.sum()) / (len(cR) + len(cH))))
# bootstrap CI of the pooled 5% catch (REASSEMBLE by chain, Handover by trial)
cR, iR, _ = job_R(fR[T5]); chs = CHAIN[iR]; uch = np.unique(chs); byc = {c: cR[chs == c] for c in uch}; cH = fH[T5][HY]
r = np.random.default_rng(0); bs = []
for _ in range(2000):
    x = np.concatenate([byc[c] for c in r.choice(uch, len(uch))]); h = r.choice(cH, len(cH)); bs.append((x.sum() + h.sum()) / (len(x) + len(h)))
res["pooled5"] = res["targets"]["0.05"]["pooled"]; res["pooled5_ci"] = [float(np.quantile(bs, .025)), float(np.quantile(bs, .975))]
res["R_job_fa5"] = float(_fa := job_R(fR[T5])[2].mean()); res["H_job_fa5"] = float(fH[T5][~HY].mean())
np.savez(f"{G6}/{RN}_rows.npz", fR5=fR[T5], uR=uR, fH5=fH[T5], uH=uH, **{"layer_" + "%s@%g" % k: v for k, v in layR.items()})

# ---------------- quiz ----------------
qpath = "experiments/goal06/quiz.json"
if not os.path.exists(qpath):
    assert RN == "r0", "quiz is built from round 0 only"
    rq = np.random.default_rng(20261206); dv = dev
    place_f = [M.id[i] for i in dv if Y[i] == 1 and VERB[i] == "place"]
    first_f = []
    for c in np.unique(CHAIN[dv]):
        m = dv[CHAIN[dv] == c]; m = m[np.argsort(SEGI[m])]
        if Y[m[0]] == 1 and len(m) > 1 and VERB[m[0]] != "place": first_f.append(M.id[m[0]])
    first_f = sorted(rq.choice(sorted(first_f), 10, replace=False).tolist())
    h_f = sorted(rq.choice(HN[HY], 10, replace=False).tolist())
    gR = dv[Y[dv] == 0]; near_R = [M.id[i] for i in gR[np.argsort(-uR[gR])][:12]]
    gH = np.where(~HY)[0]; near_H = [HN[i] for i in gH[np.argsort(-uH[gH])][:7]]
    json.dump(dict(R_fail=place_f + first_f, H_fail=h_f, R_good=near_R, H_good=near_H), open(qpath, "w"), indent=1)
Q = json.load(open(qpath)); idR = pd.Series(np.arange(len(M)), index=M.id); idH = pd.Series(np.arange(len(HN)), index=HN)
qz = dict(fail_caught=int(fR[T5][idR[Q["R_fail"]].to_numpy()].sum() + fH[T5][idH[Q["H_fail"]].to_numpy()].sum()),
          n_fail=len(Q["R_fail"]) + len(Q["H_fail"]),
          good_flagged=int(fR[T5][idR[Q["R_good"]].to_numpy()].sum() + fH[T5][idH[Q["H_good"]].to_numpy()].sum()),
          n_good=len(Q["R_good"]) + len(Q["H_good"]))
res["quiz"] = qz

# ---------------- keep rule ----------------
sp = G6 + "/state.json"; st = json.load(open(sp)) if os.path.exists(sp) else None
def paired(best_rn, n=2000):
    """paired bootstrap vs the current best: per dataset delta catch and delta job FA at 5% (chains / trials resampled)"""
    zb = np.load(f"{G6}/{best_rn}_rows.npz"); out = {}
    def pc(fl):
        d = {}
        for c in np.unique(CHAIN[dev]):
            m = dev[CHAIN[dev] == c]; m = m[np.argsort(SEGI[m])]; y = Y[m]; f = fl[m]
            d[c] = ([bool(f[k:].any()) for k in range(len(m)) if y[k] == 1], bool(f.any()) if y.sum() == 0 else None)
        return d
    A_, B_ = pc(zb["fR5"]), pc(fR[T5]); ch = np.array(list(A_)); r = np.random.default_rng(0); dc, df = [], []
    for _ in range(n):
        smp = r.choice(ch, len(ch)); ca = [x for c in smp for x in A_[c][0]]; cb = [x for c in smp for x in B_[c][0]]
        ga = [A_[c][1] for c in smp if A_[c][1] is not None]; gb = [B_[c][1] for c in smp if B_[c][1] is not None]
        dc.append(np.mean(cb) - np.mean(ca)); df.append(np.mean(gb) - np.mean(ga))
    out["R"] = dict(dc=float(np.mean(dc)), dc_ci=[float(x) for x in np.quantile(dc, [.025, .975])], df=float(np.mean(df)),
                    df_ci=[float(x) for x in np.quantile(df, [.025, .975])], fa=res["R_job_fa5"])
    hb, hn = zb["fH5"], fH[T5]; idx = np.arange(len(HY)); dc, df = [], []
    for _ in range(n):
        smp = r.choice(idx, len(idx)); yy = HY[smp]
        dc.append(hn[smp][yy].mean() - hb[smp][yy].mean()); df.append(hn[smp][~yy].mean() - hb[smp][~yy].mean())
    out["H"] = dict(dc=float(np.mean(dc)), dc_ci=[float(x) for x in np.quantile(dc, [.025, .975])], df=float(np.mean(df)),
                    df_ci=[float(x) for x in np.quantile(df, [.025, .975])], fa=res["H_job_fa5"])
    return out
if st is None:
    keep, why = True, "baseline"
elif CFG.get("rule") == "per_dataset":
    b = st["best"]; pdx = paired(b["round"]); res["paired_vs_best"] = dict(best=b["round"], **pdx)
    gain = [k for k, v in pdx.items() if v["dc_ci"][0] > 0 and v["fa"] <= 0.06]
    worse = [k for k, v in pdx.items() if v["dc_ci"][1] < 0 or v["df_ci"][0] > 0 or v["fa"] > 0.06]
    checks = dict(real_gain_on=gain, worse_on=worse, quiz_fail=qz["fail_caught"] >= b["quiz"]["fail_caught"],
                  quiz_good=qz["good_flagged"] <= b["quiz"]["good_flagged"])
    keep = bool(gain) and not worse and checks["quiz_fail"] and checks["quiz_good"]; why = checks
else:
    b = st["best"]; checks = dict(beats_ci=res["pooled5"] > b["pooled5_ci"][1], quiz_fail=qz["fail_caught"] >= b["quiz"]["fail_caught"],
                                  quiz_good=qz["good_flagged"] <= b["quiz"]["good_flagged"], fa_R=res["R_job_fa5"] <= 0.06, fa_H=res["H_job_fa5"] <= 0.06)
    keep = all(checks.values()); why = checks
res["kept"], res["why"], res["secs"] = keep, why, round(time.time() - t0)
log = (st or {}).get("log", []) + [dict(round=RN, pooled5=res["pooled5"], ci=res["pooled5_ci"], kept=keep)]
streak = 0 if keep else (0 if CFG.get("reset_streak") else (st or {}).get("no_gain_streak", 0)) + 1
json.dump(dict(best=res if keep else st["best"], best_cfg=CFG if keep else st["best_cfg"], log=log, no_gain_streak=streak), open(sp, "w"), indent=1, default=float)
json.dump(res, open(f"{G6}/{RN}.json", "w"), indent=1, default=float)
t5 = res["targets"]["0.05"]
pv = res.get("paired_vs_best")
if pv: print(f"{RN} paired vs {pv['best']}: R dcatch {pv['R']['dc']*100:+.1f} pts {[round(x*100,1) for x in pv['R']['dc_ci']]} dFA {pv['R']['df']*100:+.1f} {[round(x*100,1) for x in pv['R']['df_ci']]} | H dcatch {pv['H']['dc']*100:+.1f} {[round(x*100,1) for x in pv['H']['dc_ci']]} dFA {pv['H']['df']*100:+.1f} {[round(x*100,1) for x in pv['H']['df_ci']]}", flush=True)
print(f"{RN}: pooled5 {res['pooled5']:.3f} {[round(x,3) for x in res['pooled5_ci']]} | R job {t5['R_job']} fa {t5['R_job_fa']} place {t5['R_place']} | "
      f"H job {t5['H_job']} fa {t5['H_job_fa']} | quiz {qz} | {'KEPT' if keep else 'reverted'} {why} | streak {streak} | {res['secs']}s", flush=True)
