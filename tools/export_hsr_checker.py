#!/usr/bin/env python3
"""export_hsr_checker.py <out_dir> — the frozen HSR checker (config d8ae9b7784b7362b, VALIDATION split only) for the
QNX guest checker process.

1. Refit the frozen config on the host exactly as batch b06_real_v3 validated it: core.model("logreg") fit on the
   search rows of the working cache (runs/system/cache/hsr.npz; data.load asserts no sealed group is in it), scored on
   the validation rows. No new data, no tuning. The sealed files are never read.
2. Check it reproduces the stored validation scores (runs/system/batches/b06_real_v3/val/hsr__d8ae9b7784b7362b.npz).
3. Export the pipeline's parameters (imputer medians, scaler mean/scale, coefficients, intercept) and re-check the
   plugin's float32 math (the C evaluator in tools/checker_proc.c does the same) against the stored scores.
4. Pick 20 validation rows by a fixed rule and write their features and stored scores.
Writes to <out_dir> (git-ignored runs/: weights and dataset-derived features are not committed):
  hsr_logreg.params   text: n, then medians, means, scales, coefs (one line each), then the intercept
  rows20.txt          text: one line per row: row_id stored_p_fail feature values...
  export.json         provenance, tolerances, the 20-row rule and the frozen operating point
Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "experiments", "system"))
os.chdir(ROOT)
import core  # noqa: E402
import data  # noqa: E402

SHA = "d8ae9b7784b7362b"
VAL = f"runs/system/batches/b06_real_v3/val/hsr__{SHA}"
TOL_REFIT = 1e-12   # same code path, float64: expected identical
TOL_F32 = 1e-5      # the plugin's float32 evaluation vs the stored float64 score


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    cfg = json.load(open(VAL + ".json"))["config"]
    assert core.config_sha(cfg) == SHA, "config sha mismatch"
    assert cfg["model"] == "logreg", cfg
    stored = np.load(VAL + ".npz", allow_pickle=False)
    d = data.load("hsr")                                  # working cache only; asserts no sealed group is in it
    sr, vr = np.where(d["split"]["search"])[0], np.where(d["split"]["validation"])[0]
    assert np.array_equal(vr, stored["rows"]), "validation rows differ from the stored ones"
    X = np.hstack([d["blocks"][b] for b in cfg["features"]]).astype(np.float32)
    y = d["y"]
    m = core.model("logreg").fit(X[sr], y[sr])
    sv = m.score(X[vr])
    d_refit = float(np.max(np.abs(sv - stored["score"])))
    if d_refit > TOL_REFIT:
        sys.exit(f"STOP: the refit does not reproduce the stored validation scores (max diff {d_refit:g})")
    imp, sc, lr = m.m.named_steps["simpleimputer"], m.m.named_steps["standardscaler"], m.m.named_steps["logisticregression"]
    med, mean, scale = imp.statistics_.astype(np.float32), sc.mean_.astype(np.float32), sc.scale_.astype(np.float32)
    w, b = lr.coef_[0].astype(np.float32), np.float32(lr.intercept_[0])

    def plugin(x):   # float32, the same steps as tools/checker_proc.c
        x = np.where(np.isnan(x), med, x).astype(np.float32)
        z = ((x - mean) / scale).astype(np.float32)
        t = np.float32(np.dot(z.astype(np.float32), w) + b)
        return float(np.float32(1.0) / (np.float32(1.0) + np.exp(-t, dtype=np.float32)))

    pf = np.array([plugin(X[i]) for i in vr])
    d_f32 = float(np.max(np.abs(pf - stored["score"])))
    if d_f32 > TOL_F32:
        sys.exit(f"STOP: the exported float32 math differs from the stored scores (max diff {d_f32:g})")
    op = json.load(open("runs/system/checker_review/step2.json"))["hsr"]["operating_point"]
    t_pass, t_fail = op["t_pass"], op["t_fail"]

    def verdict(p):
        return "WORKED" if p <= t_pass else "FAILED_RETRY" if p > t_fail else "UNSURE"
    same_verdict = all(verdict(a) == verdict(b2) for a, b2 in zip(pf, stored["score"]))
    if not same_verdict:
        sys.exit("STOP: a row's verdict flips between the float32 plugin and the stored score")
    # 20 rows, fixed rule: sort the validation rows by row id; take every row in the unsure band, then fill with the
    # lowest-id goods and failures alternately until there are 20 (at most 7 unsure, so both decided kinds appear)
    order = np.argsort(vr)
    rows = [(int(vr[k]), float(stored["score"][k]), int(y[vr[k]])) for k in order]
    uns = [r for r in rows if t_pass < r[1] <= t_fail][:7]
    goods = [r for r in rows if r[1] <= t_pass]
    fails = [r for r in rows if r[1] > t_fail]
    pick = list(uns)
    gi = fi = 0
    while len(pick) < 20 and (gi < len(goods) or fi < len(fails)):
        if gi < len(goods) and (gi <= fi or fi >= len(fails)):
            pick.append(goods[gi]); gi += 1
        elif fi < len(fails):
            pick.append(fails[fi]); fi += 1
    pick.sort()
    with open(os.path.join(out, "hsr_logreg.params"), "w") as f:
        f.write(f"{len(w)}\n")
        for arr in (med, mean, scale, w):
            f.write(" ".join(repr(float(v)) for v in arr) + "\n")
        f.write(repr(float(b)) + "\n")
    with open(os.path.join(out, "rows20.txt"), "w") as f:
        for rid, p, _ in pick:
            f.write(f"{rid} {p!r} " + " ".join("nan" if np.isnan(v) else repr(float(v)) for v in X[rid]) + "\n")
    json.dump(dict(split="validation", config_sha=SHA, batch="b06_real_v3", n_features=int(len(w)),
                   n_validation_rows=int(len(vr)), refit_max_diff=d_refit, float32_max_diff=d_f32,
                   tolerance_refit=TOL_REFIT, tolerance_float32=TOL_F32, verdicts_identical_all_89=same_verdict,
                   operating_point=dict(source="runs/system/checker_review/step2.json", t_pass=t_pass, t_fail=t_fail,
                                        q=op["q"], scale="p_fail (higher = more likely failed)"),
                   rule_20="validation rows sorted by row id; all unsure-band rows (at most 7), then lowest-id goods "
                           "and failures alternately to 20",
                   rows=[dict(row=r, stored_p_fail=p, label_failed=bool(lab), offline_verdict=verdict(p))
                         for r, p, lab in pick]),
              open(os.path.join(out, "export.json"), "w"), indent=1)
    print(f"refit max diff {d_refit:g}; float32 max diff {d_f32:g} (tol {TOL_F32:g}); verdicts identical on all 89; "
          f"20 rows: {sum(1 for r in pick if verdict(r[1]) == 'UNSURE')} unsure, "
          f"{sum(1 for r in pick if verdict(r[1]) == 'WORKED')} worked, {sum(1 for r in pick if verdict(r[1]) == 'FAILED_RETRY')} failed")


if __name__ == "__main__":
    main()
