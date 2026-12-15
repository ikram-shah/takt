# checker_review.py — overnight checker honesty pass (2026-12-08/09). Steps 1-3, each checkpointed to runs/system/checker_review/stepN.json
# (a finished step is skipped on resume). Held-out = the system VALIDATION split; SEALED SETS ARE NEVER OPENED. Thresholds come from the
# SEARCH split's out-of-fold scores only. Configs = the judge-approved incumbents (REASSEMBLE: the b06 baseline, which does not pass the gates;
# labelled). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data
CK = "runs/system/checker_review"; os.makedirs(CK, exist_ok=True); OUTR = "experiments/system/reports/checker_review"; os.makedirs(OUTR, exist_ok=True)
SRC = {"hsr": ("b06_real_v3", "d8ae9b7784b7362b"), "reassemble": ("b06_real_v3", "387fb47d252c143b"),
       "droid:CLVR": ("b06_real_v3", "2d637e13c274a004"), "droid:RAIL": ("b06_real_v3", "2d637e13c274a004"),
       "droid:RPL": ("b06_real_v3", "d437c7b616d2534c"), "droid:TRI": ("b06_real_v3", "2d637e13c274a004"),
       "droid:IRIS": ("b01r", "9b1800cac3d1303d"), "droid:PennPAL": ("b01r", "9b1800cac3d1303d")}
STATUS = {"hsr": "judge PASS (gates v3)", "reassemble": "baseline; NO config passes the gates", "droid:CLVR": "judge PASS", "droid:RAIL": "judge PASS",
          "droid:RPL": "judge PASS", "droid:TRI": "judge PASS", "droid:IRIS": "excluded (collector confound); baseline shown",
          "droid:PennPAL": "FAIL (3 validation failures); baseline shown"}
# failure-type mapping to the requested categories (missed grasp, drop, misplacement, collision, timeout, other)
def ftype_map(ds, t):
    if t in ("ok", "success", "none") and ds != "droid": pass
    if ds == "hsr": return {"ok": "success", "drop": "drop [dataset label]", "no grasp/release": "missed grasp [dataset label 'no grasp/release']", "no approach": "other [dataset label 'no approach']"}[t]
    if ds == "reassemble": return {"pick": "missed grasp [derived: failed 'pick' action]", "insert": "misplacement [derived: failed 'insert' action]",
                                   "place": "misplacement [derived: failed 'place' action]", "remove": "other [derived: failed 'remove' action]"}.get(t, "other [derived]")
    return "other [DROID records no failure type]"
SMALL = 20
def cell(k, n): return dict(k=int(k), n=int(n), rate=round(k / n, 4) if n else None, ci=core.wilson(int(k), int(n)), too_small=bool(n < SMALL))
def load(ds):
    b, sha = SRC[ds]; key = ds.replace(":", "_"); d = data.load(ds)
    return d, np.load(f"runs/system/batches/{b}/search/{key}__{sha}.npz"), np.load(f"runs/system/batches/{b}/val/{key}__{sha}.npz")

# ------------------------------------------------------------------------------------------------ step 1: per-failure-type table
p1 = f"{CK}/step1.json"
if not os.path.exists(p1):
    S1 = {}
    for ds in SRC:
        d, s, v = load(ds); vr = v["rows"]; y = d["y"][vr].astype(bool); ft = np.array([ftype_map(ds, t) for t in d["ftype"][vr]])
        S1[ds] = dict(status=STATUS[ds], config_sha=SRC[ds][1], split="validation (held out from search; sealed never opened)")
        for pt, key in (("1%", "f1"), ("5%", "f5")):
            f = v[key].astype(bool); tp, fp = int((f & y).sum()), int((f & ~y).sum())
            rows = {t: dict(count=int((y & (ft == t)).sum()), recall=cell((f & y & (ft == t)).sum(), (y & (ft == t)).sum()),
                            precision="n/a per type (a false alarm has no failure type)", fpr="n/a per type") for t in sorted(set(ft[y]))}
            rows["ALL"] = dict(count=int(y.sum()), recall=cell(tp, y.sum()), precision=cell(tp, tp + fp), fpr=cell(fp, (~y).sum()))
            S1[ds][pt] = rows
    json.dump(S1, open(p1, "w"), indent=1); print("step 1 done", flush=True)
S1 = json.load(open(p1))

# ------------------------------------------------------------------------------------------------ step 2: pass / fail / uncertain
p2 = f"{CK}/step2.json"
if not os.path.exists(p2):
    S2 = {}; Q = [0.0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3]
    for ds in SRC:
        d, s, v = load(ds); ys = d["y"][s["rows"]].astype(bool); yv = d["y"][v["rows"]].astype(bool); ss, sv = s["score"], v["score"]
        t_fail = core.cut_at(ss[~ys], core.TS["1%"])                                  # 'fail' above the 1%-false-alarm cut (search OOF goods)
        curve = []
        for q in Q:
            t_pass = min(float(np.quantile(ss[ys], q)), t_fail) if q > 0 else min(float(ss.min()) - 1e-9, t_fail)   # 'pass' below the q-quantile of search failure scores
            P, F = sv <= t_pass, sv > t_fail; U = ~P & ~F; dec = P | F
            slip, wrongfail = int((P & yv).sum()), int((F & ~yv).sum())
            curve.append(dict(q=q, t_pass=t_pass, t_fail=float(t_fail), coverage=cell(dec.sum(), len(yv)), error_on_decided=cell(slip + wrongfail, dec.sum()),
                              accuracy_on_decided=cell(dec.sum() - slip - wrongfail, dec.sum()), slipped_as_pass=cell(slip, yv.sum()), wrongly_failed=cell(wrongfail, (~yv).sum()),
                              uncertain=int(U.sum()), uncertain_failures=int((U & yv).sum()), search_slip_share=round(float((ss[ys] <= t_pass).mean()), 4)))
        op = max([c for c in curve if c["search_slip_share"] <= 0.02], key=lambda c: c["q"])   # operating point chosen on SEARCH only: <= 2% of failures pass
        S2[ds] = dict(status=STATUS[ds], operating_point=op, curve=curve, note="thresholds from search out-of-fold scores; reported on validation")
    json.dump(S2, open(p2, "w"), indent=1, default=float); print("step 2 done", flush=True)
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for ds, o in S2.items():
        c = o["curve"]; ax.plot([x["coverage"]["rate"] for x in c], [x["error_on_decided"]["rate"] for x in c], marker="o", ms=3, label=ds)
    ax.set_xlabel("coverage on validation (share decided pass/fail)"); ax.set_ylabel("error on decided (validation)"); ax.set_title("Three-way checker: coverage vs error (REAL, validation)")
    ax.grid(alpha=.3); ax.legend(fontsize=7); fig.tight_layout(); fig.savefig(f"{OUTR}/coverage_vs_error.png", dpi=150)
S2 = json.load(open(p2))

# ------------------------------------------------------------------------------------------------ step 3: narrow checker
p3 = f"{CK}/step3.json"
if not os.path.exists(p3):
    # Candidate cells (working set = search + validation, sealed excluded): HSR human->robot drop 57 failures (largest dataset-LABELLED task x type cell;
    # < 100), HSR drop both directions 103, REASSEMBLE insert 180 (the dataset's per-action success label; failure type not labelled), DROID: no types.
    # Choice: REASSEMBLE insert. Config PRE-REGISTERED before any score was seen: features stat+rich+post, gbm, global cut, cross-fit group CV by recording.
    d = data.load("reassemble"); wr = d["split"]["search"] | d["split"]["validation"]; m = wr & (d["verb"] == "insert"); r = np.where(m)[0]
    X = np.hstack([d["blocks"][b] for b in ("stat", "rich", "post")])[r]; y = d["y"][r].astype(int); g = d["group"][r]; task = np.array(["insert"] * len(r))
    sc, fold = core.oof(X, y, g, "gbm"); fl = core.oof_flags(sc, fold, y, task, "global"); ret = d["retried"][r]
    out = dict(choice="REASSEMBLE insert (180 labelled insert failures in the working set; HSR's largest labelled task x type cell is human->robot drop with 57 < 100)",
               config=dict(features=["stat", "rich", "post"], model="gbm", cut="global", cv="5-fold GroupKFold by recording over search+validation; cross-fit cut"),
               n_fail=int(y.sum()), n_good=int((y == 0).sum()), auc=core.auc(y, sc))
    for k in core.TS:
        f = fl[k].astype(bool); out[k] = dict(recall=cell((f & (y == 1)).sum(), y.sum()), false_alarms=cell((f & (y == 0)).sum(), (y == 0).sum()),
                                              not_retried_recall=cell((f & (y == 1) & ~ret).sum(), ((y == 1) & ~ret).sum()))
    json.dump(out, open(p3, "w"), indent=1); print("step 3 done", flush=True)
print("ALL STEPS DONE", flush=True)
