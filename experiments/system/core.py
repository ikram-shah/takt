# core.py — provenance, models, cut rules, Wilson CIs, escapes and miss triage for the experiment system.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, json, math, hashlib, subprocess, warnings
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score
warnings.filterwarnings("ignore")
TS = {"1%": 0.009, "5%": 0.05}          # the "1% point" sets the cut at 0.9% (conformal), as in the plateau rounds

# ------------------------------------------------------------------------------------------------------------ provenance
def config_sha(cfg): return hashlib.sha256(json.dumps(cfg, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:16]
SYS = os.path.dirname(os.path.abspath(__file__))           # the code dir: a frozen git worktree when run via run_frozen.sh
def git_commit():
    c = subprocess.run(["git", "-C", SYS, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "-C", SYS, "status", "--porcelain", "--", "."], capture_output=True, text=True).stdout.strip())
    return c, dirty
def file_sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
CODE_FILES = [os.path.join(SYS, f) for f in ("core.py", "runner.py", "data.py", "splits.py", "gates.py", "sim/sensors.py", "sim/lab.py", "sim/heldout_types.py")]
def code_sha():
    """content hash of the system code that produced a result (holds even on a dirty tree)"""
    h = hashlib.sha256()
    for f in CODE_FILES: h.update(("experiments/system/" + os.path.relpath(f, SYS)).encode()); h.update(open(f, "rb").read())
    return h.hexdigest()[:16]
def provenance(d):
    return dict(data_sha=d["data_sha"], split_sha=d["split_sha"], git=git_commit(), code_sha=code_sha(), gates_sha=file_sha(os.path.join(SYS, "gates.py")))

# --------------------------------------------------------------------------------------------------------------- stats
def wilson(k, n, z=1.96):
    if n == 0: return [None, None]
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]
def k_conf(n, t): return min(n, math.ceil((n + 1) * (1 - t)))
def cut_at(ref, t):
    ref = np.sort(ref); return ref[k_conf(len(ref), t) - 1]

# -------------------------------------------------------------------------------------------------------------- models
class Bag:
    def __init__(s, n): s.n = n; s.m = [HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced", random_state=k) for k in range(n)]
    def fit(s, X, y):
        for k, m in enumerate(s.m):
            i = np.random.default_rng(k).choice(len(y), len(y)); m.fit(X[i], y[i])
        return s
    def score(s, X): return np.mean([m.predict_proba(X)[:, 1] for m in s.m], 0)
class Sk:
    def __init__(s, m): s.m = m
    def fit(s, X, y): s.m.fit(X, y); return s
    def score(s, X): return s.m.predict_proba(X)[:, 1]
class GoodOnly:                                     # novelty: trained on good runs only (sees no failure)
    def __init__(s): s.m = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), IsolationForest(n_estimators=300, random_state=0))
    def fit(s, X, y): s.m.fit(X[y == 0]); return s
    def score(s, X): return -s.m.score_samples(X)
def model(name):
    if name == "gbm": return Sk(HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced", random_state=0))
    if name == "gbm_deep": return Sk(HistGradientBoostingClassifier(max_iter=600, learning_rate=0.03, max_leaf_nodes=63, class_weight="balanced", random_state=0))
    if name.startswith("bag"): return Bag(int(name[3:]))
    if name == "logreg": return Sk(make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=0.3, class_weight="balanced", max_iter=2000)))
    if name == "goodonly": return GoodOnly()
    raise ValueError(name)

# ----------------------------------------------------------------------------------------------------------------- cuts
def ref_groups(cut, task):
    """which good scores set the cut for each row: one pool (global) or one pool per task (REASSEMBLE verb / HSR direction)"""
    return np.zeros(len(task), int) if cut == "global" else np.unique(task, return_inverse=True)[1]
def flags(score, task, ref_score, ref_task, ref_good, cut, t, min_ref=30):
    out = np.zeros(len(score), bool); allg = ref_score[ref_good]
    if cut == "global": return score > cut_at(allg, t)
    for tk in np.unique(task):
        r = ref_score[ref_good & (ref_task == tk)]; r = r if len(r) >= min_ref else allg; m = task == tk; out[m] = score[m] > cut_at(r, t)
    return out

# ------------------------------------------------------------------------------------------------------------- scoring
def oof(X, y, group, mname, folds=5):
    s = np.zeros(len(y)); fold = np.zeros(len(y), int); folds = min(folds, len(np.unique(group))); assert folds >= 3, "fewer than 3 groups"
    for i, (a, b) in enumerate(GroupKFold(folds).split(X, y, group)):
        s[b] = model(mname).fit(X[a], y[a]).score(X[b]); fold[b] = i
    return s, fold
def oof_flags(s, fold, y, task, cut):
    """cross-fit cut: rows in fold i are cut with the good scores of the other folds"""
    out = {k: np.zeros(len(y), bool) for k in TS}
    for i in np.unique(fold):
        b = fold == i
        for k, t in TS.items(): out[k][b] = flags(s[b], task[b], s[~b], task[~b], (y == 0)[~b], cut, t)
    return out
def counts(f, y, ftype, retried=None):
    y = y.astype(bool); d = dict(caught=int(f[y].sum()), n_fail=int(y.sum()), flagged=int(f[~y].sum()), n_good=int((~y).sum()))
    d["catch_ci"] = wilson(d["caught"], d["n_fail"]); d["fa_ci"] = wilson(d["flagged"], d["n_good"])
    d["by_type"] = {str(t): [int(f[y & (ftype == t)].sum()), int((y & (ftype == t)).sum())] for t in np.unique(ftype[y])}
    if retried is not None: d["not_retried"] = [int(f[y & ~retried].sum()), int((y & ~retried).sum())]
    return d
def group_permuted(y, group, seed=7):
    """labels permuted at GROUP level: the label sequences of whole groups are shuffled as blocks, so within-group runs (sessions)
    survive; a pipeline that learns session signatures, not failures, still scores high on this (added after the b03_cria leak)"""
    r = np.random.default_rng(seed); ug = np.unique(group); order = r.permutation(ug)
    idx = np.concatenate([np.where(group == g)[0] for g in ug]); seq = np.concatenate([y[group == g] for g in order])
    out = np.empty_like(y); out[idx] = seq; return out
def _null_one(args):
    X, y, group, task, mname, cut, kind, seed = args
    yp = group_permuted(y, group, seed) if kind == "group" else np.random.default_rng(seed).permutation(y)
    s, fold = oof(X, yp, group, mname); f = oof_flags(s, fold, yp, task, cut)["1%"]
    wf = [auc(yp[fold == i], s[fold == i]) for i in np.unique(fold)]; wf = [a for a in wf if a is not None]
    return dict(auc=auc(yp, s), auc_within=float(np.mean(wf)) if wf else None, catch=float(f[yp == 1].mean()), fa=float(f[yp == 0].mean()))
def null_stats(X, y, group, task, mname, cut, kind="row", n=50, real_auc=None, procs=2):
    """gates v3 (judge recommendation after b05): a NULL from n label shuffles instead of one seed. Returns mean/SD of pooled and
    within-fold AUC, mean shuffled catch minus shuffled FA at the 1% point, and the p-value of the real AUC against the null."""
    from concurrent.futures import ProcessPoolExecutor
    jobs = [(X, y, group, task, mname, cut, kind, 1000 + i) for i in range(n)]
    with ProcessPoolExecutor(procs) as ex: R = list(ex.map(_null_one, jobs))
    A = np.array([r["auc"] for r in R], float); W = np.array([r["auc_within"] for r in R if r["auc_within"] is not None], float)
    excess = np.array([r["catch"] - r["fa"] for r in R])
    return dict(kind=kind, n=n, auc_mean=round(float(np.nanmean(A)), 4), auc_sd=round(float(np.nanstd(A)), 4), auc_within_mean=round(float(W.mean()), 4) if len(W) else None,
                catch_minus_fa_mean=round(float(excess.mean()), 4), p_real=round(float((1 + np.sum(A >= real_auc)) / (n + 1)), 4) if real_auc is not None else None,
                n_groups=int(len(np.unique(group))))
def adjacency_auc(y, group):
    """how well the failure rate of a group's NEIGHBOURS (groups sorted by name = collection order where names encode it) predicts
    each row's label. High = sessions span several groups, so a split by group still leaks (the b03_cria failure)."""
    ug = np.unique(group); rate = np.array([y[group == g].mean() for g in ug]); nb = np.empty(len(ug))
    for i in range(len(ug)): nb[i] = np.mean([rate[j] for j in (i - 1, i + 1) if 0 <= j < len(ug)])
    pos = {g: i for i, g in enumerate(ug)}; return auc(y, nb[[pos[g] for g in group]])
def auc(y, s):
    try: return round(float(roc_auc_score(y, s)), 4)
    except ValueError: return None

# ------------------------------------------------------------------------------------------------------------- escapes
def escapes(d, rows, f):
    """bad parts escaping per 1,000 cycles after Takt's retry + a second check, on real traces (no independence assumption).
    REASSEMBLE: chains with the operator's observed next attempt as the retry, its real flag as the second check (lo/hi bounds).
    Others: no retries recorded -> lower bound = first-check misses."""
    y = d["y"].astype(bool); fl = np.zeros(len(y), bool); fl[rows] = f; inr = np.zeros(len(y), bool); inr[rows] = True
    if "chain" not in d:
        miss = int((y[rows] & ~f).sum()); n = len(rows)
        return dict(cycles=n, escapes_lo=miss, escapes_hi=int(y[rows].sum()), per_1000_lo=round(1000 * miss / n, 1),
                    per_1000_hi=round(1000 * int(y[rows].sum()) / n, 1), no_checker_per_1000=round(1000 * int(y[rows].sum()) / n, 1), note="no retries recorded: upper = every flagged failure's retry also fails unflagged")
    T = dict(steps=0, escapes_lo=0, escapes_hi=0, recovered=0, held=0, no_retry=0, false_stops=0, failures=0)
    ch, sg, vb = d["chain"], d["segi"], d["verb"]
    for c in np.unique(ch[rows]):
        m = np.where(inr & (ch == c))[0]; m = m[np.argsort(sg[m])]; T["steps"] += len(m)
        for k, r in enumerate(m):
            if not y[r]: T["false_stops"] += int(fl[r]); continue
            T["failures"] += 1
            if not fl[r]:
                if not fl[m[k + 1:]].any(): T["escapes_lo"] += 1; T["escapes_hi"] += 1
                continue
            nx = [x for x in m[k + 1:] if vb[x] == vb[r]]
            if not nx: T["no_retry"] += 1; T["escapes_hi"] += 1; continue
            x = nx[0]
            if not y[x]: T["recovered"] += 1
            elif fl[x]: T["held"] += 1
            else: T["escapes_lo"] += 1; T["escapes_hi"] += 1
    n = T["steps"]; T.update(per_1000_lo=round(1000 * T["escapes_lo"] / n, 1), per_1000_hi=round(1000 * T["escapes_hi"] / n, 1),
                             no_checker_per_1000=round(1000 * T["failures"] / n, 1), false_stops_per_1000=round(1000 * T["false_stops"] / n, 1))
    return T

# -------------------------------------------------------------------------------------------------------------- triage
def missing_signal(d, r):
    kind = d["name"].split(":")[0]
    if kind == "reassemble":
        if d["verb"][r] == "other": return "label noise ('no action' cannot fail)"
        if d["retried"][r]: return "post-step part state (verify tap / part camera); only the operator's retry shows it"
        if d["verb"][r] == "place": return "post-release state of the placed part (fixture camera / part-present sensor)"
        return "unknown: no recorded or named signal separates it"
    if kind == "hsr":
        if d["ftype"][r] == "drop" and "robot to human" in d["task"][r]: return "scene camera on the handover zone (drop after the robot let go)"
        if d["ftype"][r] in ("drop", "no grasp/release"): return "finger contact / grip force in the robot hand"
        return "unknown: no recorded or named signal separates it"
    if kind == "sim": return f"SIMULATION {d['ftype'][r]}: no sensor in this batch separates it"
    if kind in ("cria", "cria_lto"): return "post-step check (verify pull/tap or a part camera); CRIA records the insertion itself only"
    if kind == "ur5fail": return "instruction-aware after-image check (which object / where it should be), not just image change"
    if kind == "droid": return "wrist force/torque or a task-aware camera check (DROID is proprioception only)"
    return "unknown"
def triage(d, rows, best_flags, union_flags):
    y = d["y"].astype(bool)[rows]; miss = y & ~best_flags; learn = miss & union_flags; need = miss & ~union_flags
    by = {}
    for r in rows[need]: s = missing_signal(d, r); by[s] = by.get(s, 0) + 1
    nf = int(y.sum()); cb = int((y & best_flags).sum()); yg = ~d["y"].astype(bool)[rows]
    return dict(failures=nf, caught_best=cb, misses=int(miss.sum()), learnable_from_recorded=int(learn.sum()), needs_missing_signal=int(need.sum()),
                by_missing_signal=dict(sorted(by.items(), key=lambda kv: -kv[1])), ceiling=[cb + int(learn.sum()), nf],
                ceiling_rate=round((cb + int(learn.sum())) / max(nf, 1), 4), union_flagged_good=[int((union_flags & yg).sum()), int(yg.sum())],
                note="learnable = caught out-of-fold at the 1% point by some robot-valid config in this batch (union of configs: an optimistic upper bound; the union's own false alarms are shown)")
