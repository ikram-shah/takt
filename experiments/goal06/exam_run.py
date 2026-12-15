# exam_run.py — Goal 06 sealed exam, run ONCE (protocol locked in DECISIONS.md before any exam data was read).
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, math
_a = sys.argv; sys.argv = ["layers.py", "none"]; exec(open("experiments/goal05/layers.py").read()); sys.argv = _a
EX = ROOT + "/exam"; os.makedirs(EX, exist_ok=True); marker = EX + "/EXAM_RUN.done"
assert not os.path.exists(marker), "the exam has already been run"; open(marker, "w").write(time.ctime())
R2 = json.load(open("experiments/goal06/rounds/r2.json")); G3 = R2["R"]["model"]
def ci(flags): lo, hi = boot_rate(np.asarray(flags, bool)); return [float(lo), float(hi)]
def k_conf(n, t): return min(n, math.ceil((n + 1) * (1 - t)))
OUTR = {}

# ================= REASSEMBLE locked test =================
last = np.zeros(len(M), bool)
for c in np.unique(CHAIN):
    m = np.where(CHAIN == c)[0]; last[m[np.argmax(SEGI[m])]] = True
def run_reassemble(A, B):
    sc = layer_scores(A, B, (1.0,)); good = Y[A] == 0; out = {}
    pL = (pct(sc[("L", 1.0)][0][good], sc[("L", 1.0)][0]), pct(sc[("L", 1.0)][0][good], sc[("L", 1.0)][1]))
    oref = sc[("O", 1.0)][0][good & last[A]]       # end-of-cycle outcome check: reference = good chain-final steps
    pO = (np.where(last[A], pct(oref, sc[("O", 1.0)][0]), -1), np.where(last[B], pct(oref, sc[("O", 1.0)][1]), -1))
    for name, (fa_, fb) in {"checker": pL, "checker+end_of_cycle": (np.maximum(pL[0], pO[0]), np.maximum(pL[1], pO[1]))}.items():
        ch = CHAIN[A]; cm = np.sort([fa_[ch == c].max() for c in np.unique(ch) if Y[A][ch == c].sum() == 0]); out[name] = {}
        for t in FA_TARGETS:
            q = float(cm[max(int(np.ceil(len(cm) * (1 - t))) - 1, 0)]); out[name][t] = fb > q
    return out

def summarize_R(fl, rows):
    _, caught, fch = chain_eval({"x": fl}, rows); pos = np.array(sorted(caught)); cv = np.array([caught[i] for i in pos]); y = Y[rows]
    return dict(job_caught=int(cv.sum()), n_fail=len(cv), job_catch=float(cv.mean()), job_ci=boot_chain({"x": fl}, rows),
                escaped=int((~cv).sum()), job_fa=f"{int(fch.sum())}/{len(fch)}", job_fa_rate=float(fch.mean()),
                step_caught=f"{int(fl[y==1].sum())}/{int(y.sum())}", step_catch=float(fl[y == 1].mean()), step_ci=ci(fl[y == 1]),
                step_fa=f"{int(fl[y==0].sum())}/{int((y==0).sum())}",
                place=f"{int(sum(cv[j] for j, i in enumerate(pos) if VERB[rows][i] == 'place'))}/{int(sum(VERB[rows][i] == 'place' for i in pos))}")
t0 = time.time()
ex = run_reassemble(dev, tst)
OUTR["reassemble"] = {n: {str(t): summarize_R(v[t], tst) for t in FA_TARGETS} for n, v in ex.items()}
print("REASSEMBLE", {n: {t: (d["job_caught"], d["n_fail"], d["escaped"], d["job_fa"], d["step_caught"], d["step_fa"]) for t, d in v.items()} for n, v in OUTR["reassemble"].items()}, f"{time.time()-t0:.0f}s", flush=True)
# dev value of the same two systems (outer 5-fold by part), for comparison
dv = {n: {t: np.zeros(len(M), bool) for t in FA_TARGETS} for n in ("checker", "checker+end_of_cycle")}
for a, b in GroupKFold(5).split(dev, Y[dev], OBJ[dev]):
    o = run_reassemble(dev[a], dev[b])
    for n in o:
        for t in FA_TARGETS: dv[n][t][dev[b]] = o[n][t]
OUTR["reassemble_dev"] = {n: {str(t): summarize_R(v[t][dev], dev) for t in FA_TARGETS} for n, v in dv.items()}
print("REASSEMBLE dev", {n: {t: (d["job_caught"], d["n_fail"], d["escaped"], d["job_fa"]) for t, d in v.items()} for n, v in OUTR["reassemble_dev"].items()}, flush=True)

# ================= Handover: Kinova Gen3 (held out whole) =================
H = {s: np.load(f"{ROOT}/handover/{s}.npz") for s in ("train", "val", "test")}
def ft_feats(X, dur, task):
    s = np.zeros((len(X), 128, 22), np.float32); s[:, :, :6] = X; cols = []
    for v in series(s, ["ft"]).values(): cols += stats_of(v)
    tk = np.stack([(task == t).astype(float) for t in ("human to robot handover", "robot to human handover")], 1)
    return np.hstack([np.stack(cols, 1), tk, dur[:, None]])
cat = lambda key, rb: np.concatenate([H[s][key][H[s]["robot"] == rb] for s in ("train", "val", "test")])
splt = lambda rb: np.concatenate([np.full((H[s]["robot"] == rb).sum(), s) for s in ("train", "val", "test")])
Xh, yh = ft_feats(cat("X", "Toyota HSR"), cat("dur", "Toyota HSR"), cat("task", "Toyota HSR").astype(str)), cat("outcome", "Toyota HSR") != 0
model = gbm().fit(Xh, yh)
Xk = ft_feats(cat("X", "Kinova Gen3"), cat("dur", "Kinova Gen3"), cat("task", "Kinova Gen3").astype(str)); yk = cat("outcome", "Kinova Gen3") != 0
sk = model.predict_proba(Xk)[:, 1]; spk = splt("Kinova Gen3"); calm = (spk == "train") & ~yk; evm = yk | ((spk != "train") & ~yk)
cal = np.sort(sk[calm]); OUTR["kinova"] = dict(n_calib_good=int(calm.sum()), n_fail=int(yk.sum()), n_good_eval=int((evm & ~yk).sum()),
                                              auroc=float(roc_auc_score(yk[evm], sk[evm])), by_target={})
for t in FA_TARGETS:
    q = cal[k_conf(len(cal), t) - 1]; f = sk > q
    OUTR["kinova"]["by_target"][str(t)] = dict(caught=f"{int(f[yk].sum())}/{int(yk.sum())}", catch=float(f[yk].mean()), ci=ci(f[yk]),
                                               fa=f"{int(f[evm & ~yk].sum())}/{int((evm & ~yk).sum())}", fa_rate=float(f[evm & ~yk].mean()))
print("KINOVA", OUTR["kinova"], flush=True)

# ================= DROID (4 sealed labs) =================
D = np.load(EX + "/droid.npz"); OUTR["droid"] = dict(missing=len(json.load(open(EX + "/droid_missing.json"))), labs={})
def rz(x, ref):
    med = np.median(ref, 0); sc = 1.4826 * np.median(np.abs(ref - med), 0) + 1e-3 * np.abs(med) + 1e-6; return (x - med) / sc
pool = {t: [] for t in FA_TARGETS}; poolg = {t: [] for t in FA_TARGETS}
for lab in sorted(set(D["lab"])):
    m = D["lab"] == lab; up, lo, role = D["up"][m], D["lo"][m], D["role"][m]
    c = role == "success_calib"; e = ~c; yf = role[e] == "failure"
    raw = lambda iu, il, ru, rl: np.hstack([rz(iu, ru), -rz(il, rl)]).max(1)
    cu, cl = up[c], lo[c]
    loo = np.array([raw(cu[i:i + 1], cl[i:i + 1], np.delete(cu, i, 0), np.delete(cl, i, 0))[0] for i in range(c.sum())])
    se = raw(up[e], lo[e], cu, cl); cs = np.sort(loo); d = dict(n_calib=int(c.sum()), n_fail=int(yf.sum()), n_good=int((~yf).sum()),
                                                                auroc=float(roc_auc_score(yf, se)), by_target={})
    for t in FA_TARGETS:
        f = se > cs[k_conf(len(cs), t) - 1]; pool[t].append(f[yf]); poolg[t].append(f[~yf])
        d["by_target"][str(t)] = dict(caught=f"{int(f[yf].sum())}/{int(yf.sum())}", catch=float(f[yf].mean()), ci=ci(f[yf]),
                                      fa=f"{int(f[~yf].sum())}/{int((~yf).sum())}", fa_rate=float(f[~yf].mean()))
    OUTR["droid"]["labs"][lab] = d
OUTR["droid"]["pooled"] = {str(t): dict(caught=f"{int(np.concatenate(pool[t]).sum())}/{len(np.concatenate(pool[t]))}",
                                        catch=float(np.concatenate(pool[t]).mean()), ci=ci(np.concatenate(pool[t])),
                                        fa=f"{int(np.concatenate(poolg[t]).sum())}/{len(np.concatenate(poolg[t]))}",
                                        fa_rate=float(np.concatenate(poolg[t]).mean())) for t in FA_TARGETS}
print("DROID", {lab: {t: (v["caught"], v["fa"]) for t, v in d["by_target"].items()} for lab, d in OUTR["droid"]["labs"].items()}, OUTR["droid"]["pooled"], flush=True)
json.dump(OUTR, open(EX + "/exam_result.json", "w"), indent=1, default=float); print("saved", f"{time.time()-t0:.0f}s")
