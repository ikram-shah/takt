# miss_analysis.py — per REAL dataset: every miss of the best robot-valid config (search split, out-of-fold, 1% point) sorted into
# "learnable from what's recorded" (caught by some other robot-valid config) vs "needs a signal not recorded" (missed by all,
# named by rule), plus two ceilings: (a) the union of all robot-valid configs (optimistic, with its own false alarms) and
# (b) a budgeted ensemble: configs added in order of search catch while the union stays under 1% false alarms.
# Also the incumbent's VALIDATION misses by named signal. Plain Python, no LLM. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data
SRC = {"reassemble": "b01r", "hsr": "b01r", "droid:CLVR": "b01r", "droid:RAIL": "b01r", "droid:RPL": "b01r", "droid:TRI": "b01r",
       "droid:IRIS": "b01r", "droid:PennPAL": "b01r", "cria_lto": "b05_cria_lto"}
NOTE = {"droid:IRIS": "excluded: outcome near-determined by collector", "droid:PennPAL": "3 validation failures: undecidable",
        "cria_lto": "CRIA leave-task-out; labels confounded with collection session; the best signal is a depth reading of the final plug height"}
out = {}
for ds, b in SRC.items():
    R = json.load(open(f"experiments/system/reports/{b}/report.json"))["datasets"][ds]; d = data.load(ds); key = ds.replace(":", "_")
    res = [json.load(open(p)) for p in sorted(__import__("glob").glob(f"runs/system/batches/{b}/search/{key}__*.json"))]
    res = [r for r in res if not r["tags"].get("reads_after_step")]
    Z = {r["config_sha"]: np.load(f"runs/system/batches/{b}/search/{key}__{r['config_sha']}.npz") for r in res}
    rows = Z[res[0]["config_sha"]]["rows"]; y = d["y"][rows].astype(bool)
    order = sorted(res, key=lambda r: -r["search"]["1%"]["caught"]); best = order[0]; fb = Z[best["config_sha"]]["f1"].astype(bool)
    union = np.any([Z[k]["f1"] for k in Z], 0)
    # budgeted ensemble: add configs while the union's false alarms stay under 1% of good runs
    ens = np.zeros(len(y), bool); used = []
    for r in order:
        f = ens | Z[r["config_sha"]]["f1"].astype(bool)
        if f[~y].mean() < 0.01: ens = f; used.append(r["config_sha"])
    miss = y & ~fb; learn = miss & union; need = miss & ~union; sig = {}
    for r_ in rows[need]: s = core.missing_signal(d, r_); sig[s] = sig.get(s, 0) + 1
    nf, ng = int(y.sum()), int((~y).sum())
    inc = R["incumbent"]; vf = np.load(f"runs/system/batches/{b}/val/{key}__{inc['config_sha']}.npz"); vr = vf["rows"]; vm = d["y"][vr].astype(bool) & ~vf["f1"].astype(bool)
    vsig = {}
    for r_ in vr[vm]: s = core.missing_signal(d, r_); vsig[s] = vsig.get(s, 0) + 1
    out[ds] = dict(batch=b, note=NOTE.get(ds, ""), search_failures=nf, search_good=ng,
                   best_config=dict(sha=best["config_sha"], config=best["config"], caught=int((fb & y).sum()), flagged=int((fb & ~y).sum()), catch_ci=core.wilson(int((fb & y).sum()), nf)),
                   misses=int(miss.sum()), learnable_from_recorded=int(learn.sum()), needs_signal_not_recorded=int(need.sum()), needs_by_signal=dict(sorted(sig.items(), key=lambda kv: -kv[1])),
                   ceiling_union=dict(caught=int((union & y).sum()), flagged=int((union & ~y).sum()), n_good=ng, n_configs=len(Z)),
                   ceiling_budgeted_1pct=dict(caught=int((ens & y).sum()), flagged=int((ens & ~y).sum()), n_good=ng, n_configs=len(used), catch_ci=core.wilson(int((ens & y).sum()), nf)),
                   incumbent_validation=dict(sha=inc["config_sha"], caught=inc["val"]["1%"]["caught"], n_fail=inc["val"]["1%"]["n_fail"], flagged=inc["val"]["1%"]["flagged"],
                                             n_good=inc["val"]["1%"]["n_good"], misses_by_signal=dict(sorted(vsig.items(), key=lambda kv: -kv[1]))))
json.dump(out, open("experiments/system/reports/miss_analysis.json", "w"), indent=1, default=str)
L = ["# Miss analysis per REAL dataset (search split, out-of-fold, 1% point)", "",
     "Learnable = caught by some other robot-valid config in the batch. Needs a signal = missed by every config, named by rule. "
     "Ceilings: the union of all configs (optimistic; its own false alarms shown) and a budgeted ensemble that stays under 1% false alarms.", "",
     "| dataset | failures | best config caught · flagged | misses | learnable | needs a signal | union ceiling (flagged) | budgeted ensemble <1% FA |", "|---|---|---|---|---|---|---|---|"]
for ds, o in out.items():
    b, u, e = o["best_config"], o["ceiling_union"], o["ceiling_budgeted_1pct"]
    L.append(f"| {ds} | {o['search_failures']} | {b['caught']} · {b['flagged']}/{o['search_good']} | {o['misses']} | {o['learnable_from_recorded']} | {o['needs_signal_not_recorded']} | "
             f"{u['caught']} ({u['flagged']}/{u['n_good']}) | {e['caught']} at {e['flagged']}/{e['n_good']} ({e['n_configs']} configs) |")
L.append("")
for ds, o in out.items():
    L += [f"## {ds}" + (f" — {o['note']}" if o["note"] else ""), "", f"- needs a signal not recorded ({o['needs_signal_not_recorded']}): " + "; ".join(f"{k}: {n}" for k, n in o["needs_by_signal"].items()),
          f"- incumbent / baseline on validation: {o['incumbent_validation']['caught']}/{o['incumbent_validation']['n_fail']} caught at {o['incumbent_validation']['flagged']}/{o['incumbent_validation']['n_good']}; misses: " +
          "; ".join(f"{k}: {n}" for k, n in o["incumbent_validation"]["misses_by_signal"].items()), ""]
open("experiments/system/reports/miss_analysis.md", "w").write("\n".join(L)); print("\n".join(L[:16]))
