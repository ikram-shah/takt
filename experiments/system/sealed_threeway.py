# sealed_threeway.py — apply the FROZEN three-way rule (commit only when confident, reject only when confident, else a person) to every
# sealed split that has frozen thresholds, ONCE (user instruction 2026-12-10). Thresholds = the operating points fixed in the checker review
# (runs/system/checker_review/step2.json: chosen on search out-of-fold scores, reported on validation); NOT changed here.
# The model is the exact validation model (fit on the search split only); before touching a sealed file the script re-scores the validation
# rows and asserts the saved validation scores are reproduced, so the frozen thresholds apply on the same score scale.
# Each sealed file's SHA-256 is checked against SEALED_MANIFEST.json; a one-shot marker <key>__threeway.DONE is written BEFORE scoring.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data
S2 = json.load(open("runs/system/checker_review/step2.json")); MAN = json.load(open("experiments/system/splits/SEALED_MANIFEST.json"))
SRC = {"hsr": ("b06_real_v3", "d8ae9b7784b7362b"), "reassemble": ("b06_real_v3", "387fb47d252c143b"), "droid:CLVR": ("b06_real_v3", "2d637e13c274a004"),
       "droid:RAIL": ("b06_real_v3", "2d637e13c274a004"), "droid:RPL": ("b06_real_v3", "d437c7b616d2534c"), "droid:TRI": ("b06_real_v3", "2d637e13c274a004"),
       "droid:IRIS": ("b01r", "9b1800cac3d1303d"), "droid:PennPAL": ("b01r", "9b1800cac3d1303d")}
OUT = "experiments/system/reports/sealed_threeway"; os.makedirs(OUT, exist_ok=True); res = {}
for ds, (b, sha) in SRC.items():
    key = ds.replace(":", "_"); mark = f"runs/system/sealed/{key}__threeway.DONE"
    if os.path.exists(mark): res[ds] = json.load(open(f"{OUT}/{key}.json")); continue
    cfg = json.load(open(f"runs/system/batches/{b}/val/{key}__{sha}.json"))["config"]; op = S2[ds]["operating_point"]; t_pass, t_fail = op["t_pass"], op["t_fail"]
    d = data.load(ds); sr, vr = np.where(d["split"]["search"])[0], np.where(d["split"]["validation"])[0]
    X = np.hstack([d["blocks"][k] for k in cfg["features"]]); m = core.model(cfg["model"]).fit(X[sr], d["y"][sr])
    v = np.load(f"runs/system/batches/{b}/val/{key}__{sha}.npz"); assert (v["rows"] == vr).all()
    assert np.allclose(m.score(X[vr]), v["score"], atol=1e-9), f"{ds}: validation scores not reproduced; refusing to open the sealed file"
    ent = MAN[ds]; assert core.file_sha(ent["file"]) == ent["sha256"], f"{ds}: sealed file hash changed"
    open(mark, "w").write(f"{time.ctime()} config {sha} t_pass {t_pass} t_fail {t_fail}")
    z = np.load(ent["file"]); Xs = np.nan_to_num(np.hstack([z[f"B_{k}"] for k in cfg["features"]])) if ds.startswith("droid") else np.hstack([z[f"B_{k}"] for k in cfg["features"]])
    s = m.score(Xs); y = z["y"].astype(bool); P, F = s <= t_pass, s > t_fail; dec = P | F; slip = int((P & y).sum()); wf = int((F & ~y).sum())
    r = dict(dataset=ds, config_sha=sha, config=cfg, t_pass=t_pass, t_fail=t_fail, q=op["q"], sealed_sha256=ent["sha256"], sealed_rows=int(len(y)),
             sealed_failures=int(y.sum()), sealed_good=int((~y).sum()),
             failures_let_through_as_good=[slip, int(y.sum()), core.wilson(slip, int(y.sum()))], decided=[int(dec.sum()), int(len(y)), core.wilson(int(dec.sum()), int(len(y)))],
             correct_among_decided=[int(dec.sum()) - slip - wf, int(dec.sum()), core.wilson(int(dec.sum()) - slip - wf, int(dec.sum()))], goods_rejected=[wf, int((~y).sum())],
             sent_to_person=int((~dec).sum()), validation_scores_reproduced=True, git=core.git_commit(), t=time.ctime())
    json.dump(r, open(f"{OUT}/{key}.json", "w"), indent=1, default=float); res[ds] = r
    print(ds, "let through", r["failures_let_through_as_good"][:2], "decided", r["decided"][:2], "correct", r["correct_among_decided"][:2], flush=True)
tot = {k: sum(r[k][0] for r in res.values()) for k in ("failures_let_through_as_good", "decided", "correct_among_decided")}
n_fail = sum(r["sealed_failures"] for r in res.values()); n = sum(r["sealed_rows"] for r in res.values())
T = dict(sealed_rows=n, sealed_failures=n_fail, let_through=[tot["failures_let_through_as_good"], n_fail, core.wilson(tot["failures_let_through_as_good"], n_fail)],
         decided=[tot["decided"], n, core.wilson(tot["decided"], n)], correct_among_decided=[tot["correct_among_decided"], tot["decided"], core.wilson(tot["correct_among_decided"], tot["decided"])])
json.dump(dict(per_dataset=res, total=T), open(f"{OUT}/summary.json", "w"), indent=1, default=float); print("TOTAL", T, flush=True)
