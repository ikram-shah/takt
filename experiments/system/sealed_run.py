# sealed_run.py <dataset> — ONE-SHOT sealed scoring of the judge-approved incumbent. Refuses without an approval file for that
# exact config, refuses if the sealed file's hash changed, refuses a second run for the dataset. Train on search + validation,
# cut from out-of-fold good scores of search + validation, score the sealed rows once.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, glob, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data
ds = sys.argv[1]; skey = sys.argv[2] if len(sys.argv) > 2 else data.base(ds); key = ds.replace(":", "_") + ("" if skey == data.base(ds) else f"__{skey}"); inc = json.load(open("experiments/system/incumbent.json"))[ds]
appr = glob.glob(f"runs/system/approvals/*__{ds.replace(':', '_')}__{inc['config_sha']}.json"); assert appr, f"{ds}: no judge approval for {inc['config_sha']}"
man = json.load(open(data.SEALED_MAN))[skey]; assert core.file_sha(man["file"]) == man["sha256"], f"{ds}: sealed file hash changed"
mark = f"runs/system/sealed/{key}.DONE"; assert not os.path.exists(mark), f"{ds}: the sealed run already happened"
open(mark, "w").write(f"{time.ctime()} {inc['config_sha']}")
cfg = inc["config"]; d = data.load(ds)
tr = ~np.char.startswith(d["ftype"].astype(str), "heldout:")          # held-out types never train the sealed model (fix 2026-12-07)
d = {k: (v[tr] if isinstance(v, np.ndarray) and len(v) == len(tr) else v) for k, v in d.items()}; d["blocks"] = {b: v[tr] for b, v in d["blocks"].items()}
X = np.hstack([d["blocks"][b] for b in cfg["features"]]); y = d["y"]
s, fold = core.oof(X, y, d["group"], cfg["model"]); m = core.model(cfg["model"]).fit(X, y)
z = np.load(man["file"]); Xs = np.hstack([z[f"B_{b}"] for b in cfg["features"]]); ys = z["y"]; ss = m.score(Xs)
res = dict(dataset=ds, label="SIMULATION" if ds.startswith("sim") else "REAL (held out from this system; earlier project rounds saw these recordings)",
           config=cfg, config_sha=inc["config_sha"], sealed_key=skey, sealed_sha=man["sha256"], trained_rows=int(len(y)), heldout_rows_excluded=int((~tr).sum()), git=core.git_commit(), approval=appr[0])
for k, t in core.TS.items():
    f = core.flags(ss, z["task"], s, d["task"], y == 0, cfg["cut"], t); res[k] = core.counts(f, ys, z["ftype"])
os.makedirs("experiments/system/reports/sealed", exist_ok=True); json.dump(res, open(f"experiments/system/reports/sealed/{key}.json", "w"), indent=1, default=str)
print(json.dumps({k: {x: res[k][x] for x in ("caught", "n_fail", "flagged", "n_good", "catch_ci", "fa_ci")} for k in core.TS}))
