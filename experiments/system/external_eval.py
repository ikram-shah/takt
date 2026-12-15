# external_eval.py freeze|eval <ds> — grow the real evidence (2026-12-09).
#   freeze: build label-free features + labels from the raw files, write the held-out split (seeded, by the dataset's leak unit) to
#           experiments/system/splits/ext_<ds>.json. Nothing is fitted. The split must then be COMMITTED (its commit + time = the freeze).
#   eval:   refuses unless the split file is committed and unchanged. Runs the EXISTING checker recipe UNCHANGED (pre-registered):
#           features = trace stats of every recorded time series resampled to 128 steps (+ duration); model = 5-GBM bag; cut = 1% point
#           (conformal on out-of-fold good scores of the training part, group CV); three-way = the same rule as the checker review
#           (fail above the 1% cut; pass below the q-quantile of training failure scores, largest q with <= 2% of training failures passed).
#           Reports held-out recall, false alarms, precision, three-way coverage / accuracy / failures passed, all with Wilson 95% CIs.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, glob, subprocess, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "sim")]
import core
from sensors import trace_stats
RAW = "runs/system/raw"; CACHE = "runs/system/cache"; SPL = "experiments/system/splits"; OUT = "experiments/system/reports/external"
for d_ in (CACHE, OUT): os.makedirs(d_, exist_ok=True)
SEED = 20261209; HOLD = 0.30

def _rs(a, n=128):
    a = np.asarray(a, np.float32)
    if a.ndim == 1: a = a[:, None]
    if len(a) < 2: a = np.repeat(a[:1], 2, 0)
    t = np.linspace(0, len(a) - 1, n); i = np.floor(t).astype(int); j = np.minimum(i + 1, len(a) - 1); w = (t - i)[:, None]
    return a[i] * (1 - w) + a[j] * w

# ------------------------------------------------------------------------------------------------------------- adapters
def build_cria_all():
    """CRIA (CC BY 4.0), all 18 tasks. Row = episode; failure = episode_label 0. Signals: wrist F/T (filtered chunks), EE pose, gripper, joints.
    Held-out unit = TASK (CRIA records each outcome in long same-source runs: a task-level hold-out keeps sessions apart)."""
    import pandas as pd
    R = []
    for p in sorted(glob.glob(f"{RAW}/cria/*/*/data/chunk-*/episode_*.parquet")):
        task = p.split("/")[-4]; df = pd.read_parquet(p)
        W = np.concatenate([np.stack(w)[:n] for w, n in zip(df["observation.state.wrench_filtered_chunk"], df["observation.state.wrench_chunk_valid_len"])])
        S = np.hstack([np.stack(df["observation.state.ee_pose"]), np.stack(df["observation.state.gripper_state"]).reshape(len(df), -1), np.stack(df["observation.state.q"])])
        R.append(dict(y=int(df.episode_label.iloc[0] == 0), unit=task, task=task, x=np.hstack([trace_stats(_rs(W)[None])[0], trace_stats(_rs(S)[None])[0], [len(df) / 30.0]]),
                      rid=f"{task}/{int(df.episode_index.iloc[0])}"))
    return R
ADAPT = {"cria_all": build_cria_all}

# ------------------------------------------------------------------------------------------------------------- freeze / eval
def git(*a): return subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
def freeze(ds):
    sp = f"{SPL}/ext_{ds}.json"; assert not os.path.exists(sp), f"{ds}: split already frozen"
    R = ADAPT[ds](); y = np.array([r["y"] for r in R]); unit = np.array([r["unit"] for r in R])
    np.savez_compressed(f"{CACHE}/ext_{ds}.npz", X=np.stack([r["x"] for r in R]).astype(np.float32), y=y.astype(np.int8), unit=unit, task=np.array([r["task"] for r in R]), rid=np.array([r["rid"] for r in R]))
    ug = np.unique(unit); rng = np.random.default_rng(SEED); out = []
    for flag in (True, False):                                           # stratify units by whether they hold any failure
        g = np.array([u for u in ug if bool(y[unit == u].any()) == flag]); rng.shuffle(g); out += g[:int(round(HOLD * len(g)))].tolist()
    held = sorted(map(str, out)); hm = np.isin(unit, held)
    rec = dict(dataset=ds, seed=SEED, held_out_units=held, n_rows=int(len(y)), n_fail=int(y.sum()), held_rows=int(hm.sum()), held_fail=int(y[hm].sum()),
               cache_sha256=core.file_sha(f"{CACHE}/ext_{ds}.npz"), created=time.ctime())
    json.dump(rec, open(sp, "w"), indent=0); print("frozen", ds, {k: v for k, v in rec.items() if k != "held_out_units"}, flush=True)

def three_way(ss, ys, sv, yv):
    t_fail = core.cut_at(ss[~ys], core.TS["1%"]); best = None
    for q in (0.0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3):
        t_pass = min(float(np.quantile(ss[ys], q)), t_fail) if q > 0 else min(float(ss.min()) - 1e-9, t_fail)
        if (ss[ys] <= t_pass).mean() <= 0.02: best = (q, t_pass)
    q, t_pass = best; P, F = sv <= t_pass, sv > t_fail; dec = P | F; slip, wf = int((P & yv).sum()), int((F & ~yv).sum())
    return dict(q=q, coverage=[int(dec.sum()), len(yv), core.wilson(int(dec.sum()), len(yv))], accuracy_on_decided=[int(dec.sum()) - slip - wf, int(dec.sum()), core.wilson(int(dec.sum()) - slip - wf, int(dec.sum()))],
                failures_passed=[slip, int(yv.sum()), core.wilson(slip, int(yv.sum()))], goods_failed=[wf, int((~yv).sum())], uncertain=int((~dec).sum()))

def evaluate(ds):
    sp = f"{SPL}/ext_{ds}.json"; assert git("ls-files", sp), f"{ds}: split not committed — commit it first (that commit is the freeze)"
    assert not git("status", "--porcelain", sp), f"{ds}: split file changed since its commit"
    S = json.load(open(sp)); assert core.file_sha(f"{CACHE}/ext_{ds}.npz") == S["cache_sha256"], f"{ds}: cache changed since the freeze"
    fc = git("log", "-1", "--format=%H %cI", "--", sp).split(); z = np.load(f"{CACHE}/ext_{ds}.npz")
    X, y, unit, task = np.nan_to_num(z["X"]), z["y"].astype(bool), z["unit"], z["task"]; hm = np.isin(unit, S["held_out_units"]); tr = ~hm
    grp = np.array([f"{u}" for u in unit])                                # CV groups inside the training part
    s_tr, fold = core.oof(X[tr], y[tr].astype(int), grp[tr], "bag5"); m = core.model("bag5").fit(X[tr], y[tr].astype(int)); s_ho = m.score(X[hm])
    res = dict(dataset=ds, freeze_commit=fc[0][:10], freeze_time=fc[1], recipe="trace stats + duration; bag5 GBM; 1% conformal cut from training out-of-fold goods; three-way rule as in the checker review",
               train=dict(rows=int(tr.sum()), failures=int(y[tr].sum())), held_out=dict(rows=int(hm.sum()), failures=int(y[hm].sum()), good=int((~y[hm]).sum()), units=len(S["held_out_units"])),
               auc_held_out=core.auc(y[hm], s_ho))
    for k, t in core.TS.items():
        f = s_ho > core.cut_at(s_tr[~y[tr]], t); tp, fp = int((f & y[hm]).sum()), int((f & ~y[hm]).sum())
        res[k] = dict(recall=[tp, int(y[hm].sum()), core.wilson(tp, int(y[hm].sum()))], false_alarms=[fp, int((~y[hm]).sum()), core.wilson(fp, int((~y[hm]).sum()))],
                      precision=[tp, tp + fp, core.wilson(tp, tp + fp)])
    res["three_way"] = three_way(s_tr, y[tr], s_ho, y[hm])
    json.dump(res, open(f"{OUT}/{ds}.json", "w"), indent=1, default=float); print("eval", ds, json.dumps({k: res[k] for k in ("held_out", "auc_held_out", "1%")}, default=float), flush=True)

if __name__ == "__main__":
    {"freeze": freeze, "eval": evaluate}[sys.argv[1]](sys.argv[2])
