# checker_review_items67.py — item 7 (confusion matrices with Wilson CIs: best, median, sim side by side) and the sealed-set freeze
# table (commit + time each sealed file entered SEALED_MANIFEST.json, and whether/when it was opened). Reads saved flags only;
# opens no sealed file. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, glob, subprocess
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data
def cm(f, y):
    tp, fn, fp, tn = int((f & y).sum()), int((~f & y).sum()), int((f & ~y).sum()), int((~f & ~y).sum())
    return dict(TP=tp, FN=fn, FP=fp, TN=tn, recall=[tp, tp + fn, core.wilson(tp, tp + fn)], specificity=[tn, tn + fp, core.wilson(tn, tn + fp)],
                precision=[tp, tp + fp, core.wilson(tp, tp + fp)], f1=[round(2 * tp / max(2 * tp + fp + fn, 1), 4), core.wilson(2 * tp, 2 * tp + fp + fn)])
SETS = {"reassemble": ("b01r", "387fb47d252c143b"), "hsr": ("b06_real_v3", "d8ae9b7784b7362b"), "droid:CLVR": ("b06_real_v3", "2d637e13c274a004"),
        "droid:RAIL": ("b06_real_v3", "2d637e13c274a004"), "droid:RPL": ("b06_real_v3", "d437c7b616d2534c"), "droid:TRI": ("b06_real_v3", "2d637e13c274a004"),
        "droid:IRIS": ("b01r", "9b1800cac3d1303d"), "droid:PennPAL": ("b01r", "9b1800cac3d1303d"), "cria_lto": ("b05_cria_lto", "bc0f535eedc73e58"),
        "ur5fail": ("b04_ur5fail", "d154942fe5ca09e5")}
GRID = {"reassemble": "b01r", "hsr": "b01r", "droid:CLVR": "b01r", "droid:RAIL": "b01r", "droid:RPL": "b01r", "droid:TRI": "b01r", "droid:IRIS": "b01r",
        "droid:PennPAL": "b01r", "cria_lto": "b05_cria_lto", "ur5fail": "b04_ur5fail"}
out = {}
for ds, (vb, vsha) in SETS.items():
    d = data.load(ds); key = ds.replace(":", "_")
    v = np.load(f"runs/system/batches/{vb}/val/{key}__{vsha}.npz"); yv = d["y"][v["rows"]].astype(bool)
    R = [json.load(open(p)) for p in glob.glob(f"runs/system/batches/{GRID[ds]}/search/{key}__*.json")]
    R = sorted([r for r in R if not r["tags"].get("reads_after_step")], key=lambda r: r["search"]["1%"]["caught"])
    best, med = R[-1], R[len(R) // 2]
    def srch(r):
        z = np.load(f"runs/system/batches/{GRID[ds]}/search/{key}__{r['config_sha']}.npz"); return cm(z["f1"].astype(bool), d["y"][z["rows"]].astype(bool))
    out[ds] = dict(validation_incumbent_or_baseline=dict(config_sha=vsha, **cm(v["f1"].astype(bool), yv)),
                   search_best=dict(config_sha=best["config_sha"], config=best["config"], **srch(best)),
                   search_median=dict(config_sha=med["config_sha"], config=med["config"], n_configs=len(R), **srch(med)))
d = data.load("sim"); z = np.load("runs/system/batches/b02r_sim/val/sim_tap__2555c35fd8647420.npz"); z0 = np.load("runs/system/batches/b02r_sim/val/sim_none__6fc294b05b6183ad.npz")
out["SIMULATION sim:tap (validation)"] = cm(z["f1"].astype(bool), d["y"][z["rows"]].astype(bool)); out["SIMULATION sim:none (validation)"] = cm(z0["f1"].astype(bool), d["y"][z0["rows"]].astype(bool))
for k, f in (("SIMULATION sim:tap (fresh sealed, run once)", "sim_tap__sim_fresh"), ("SIMULATION sim:none (fresh sealed, run once)", "sim_none__sim_fresh")):
    j = json.load(open(f"experiments/system/reports/sealed/{f}.json"))["1%"]; tp, n, fp, g = j["caught"], j["n_fail"], j["flagged"], j["n_good"]
    out[k] = dict(TP=tp, FN=n - tp, FP=fp, TN=g - fp, recall=[tp, n, core.wilson(tp, n)], specificity=[g - fp, g, core.wilson(g - fp, g)], precision=[tp, tp + fp, core.wilson(tp, tp + fp)],
                  f1=[round(2 * tp / (2 * tp + fp + n - tp), 4), core.wilson(2 * tp, 2 * tp + fp + n - tp)])
# sealed freeze table: the first commit whose SEALED_MANIFEST.json contains each key, its time, and the one-shot marker
man = json.load(open("experiments/system/splits/SEALED_MANIFEST.json")); fz = {}
log = subprocess.run(["git", "log", "--reverse", "--format=%H %cI", "--", "experiments/system/splits/SEALED_MANIFEST.json"], capture_output=True, text=True).stdout.split("\n")
for line in [l for l in log if l]:
    h, t = line.split(); m = json.loads(subprocess.run(["git", "show", f"{h}:experiments/system/splits/SEALED_MANIFEST.json"], capture_output=True, text=True).stdout or "{}")
    for k in m:
        if k not in fz: fz[k] = dict(frozen_commit=h[:10], frozen_time=t, sha256=m[k]["sha256"][:16], rows=m[k]["rows"], failures=m[k]["failures"])
for k in fz:
    marks = glob.glob(f"runs/system/sealed/*{k.replace(':', '_')}*.DONE") if k != "sim" else glob.glob("runs/system/sealed/sim_*.DONE")
    fz[k]["opened"] = [dict(marker=os.path.basename(p), when=open(p).read().strip()) for p in marks] or "never opened"
    fz[k]["sha_unchanged_since_freeze"] = (man[k]["sha256"][:16] == fz[k]["sha256"])
out["_sealed_freeze"] = fz
json.dump(out, open("experiments/system/reports/checker_review/items67.json", "w"), indent=1, default=float); print("items 6-7 done")
