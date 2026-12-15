# item4.py — Goal 04 item 4: place-action and early-catch weakness. Validation (dev pool, parts held out) only.
# Keep rule (fixed before running): a change is kept if it improves the metric it targets (whole / early / place catch)
# AND whole-action catch drops <= 1 pt vs the current best AND realised false alarms are <= 6% for both the whole-action
# and the half-way check. Cuts at 3% inner false alarms (as R9). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import json, numpy as np
exec(open("experiments/goal04/g4lib.py").read())
R9 = dict(groups=["ft", "grip", "joint"], dur=True)
ROUNDS = [
    ("G1", "per-action-type models (one GBM per verb; pooled model if a verb has <5 failures in the fold)", "place",
     lambda c: dict(c, per_verb=True)),
    ("G2", "+ residuals vs the mean successful trace of that verb (|F|, |T|, gripper width; linear time-normalised; templates from training rows only)",
     "early", lambda c: dict(c, res_groups=["ftn", "grip"])),
    ("G3", "fusion: logit-average of a force/gripper model and a joint-trajectory model (per-joint velocity + efforts)", "whole",
     lambda c: dict(fuse=[dict(c, groups=["ft", "grip"]), dict(c, groups=["jointvel", "joint"])])),
]
def evalc(cfg):
    w, sw, fw = validate(cfg, 1.0); e, se, fe = validate(cfg, 0.5); return dict(whole=w, early=e), (sw, se)
log = []; best_cfg = R9; t0 = time.time()
base, oo = evalc(R9); log.append(dict(round="G0", change="R9 baseline (re-run on the host)", target="-", cfg=R9, res=base, kept=True))
np.savez(OUT + "/G0_oof.npz", whole=oo[0], early=oo[1]); best = base
print("G0", short(dict(w=base["whole"]["catch"], wfa=base["whole"]["fa"], e=base["early"]["catch"], efa=base["early"]["fa"], pl=base["whole"]["place_catch"])), f"{time.time()-t0:.0f}s", flush=True)
for name, change, target, mk in ROUNDS:
    cfg = mk(best_cfg); r, oo = evalc(cfg); np.savez(OUT + f"/{name}_oof.npz", whole=oo[0], early=oo[1])
    tgt = {"whole": r["whole"]["catch"] - best["whole"]["catch"], "early": r["early"]["catch"] - best["early"]["catch"],
           "place": r["whole"]["place_catch"] - best["whole"]["place_catch"]}[target]
    keep = (tgt > 1e-9 and r["whole"]["catch"] >= best["whole"]["catch"] - 0.01 and r["whole"]["fa"] <= 0.06 and r["early"]["fa"] <= 0.06)
    log.append(dict(round=name, change=change, target=target, cfg=cfg, res=r, kept=bool(keep), vs=log[-1]["round"] if keep else None))
    print(name, short(dict(w=r["whole"]["catch"], wfa=r["whole"]["fa"], e=r["early"]["catch"], efa=r["early"]["fa"], pl=r["whole"]["place_catch"])),
          "KEPT" if keep else "reverted", f"{time.time()-t0:.0f}s", flush=True)
    if keep: best_cfg, best = cfg, r
    json.dump(log, open(OUT + "/item4.json", "w"), indent=1, default=lambda v: float(v) if np.isscalar(v) else [float(x) for x in v])
print("BEST", json.dumps(best_cfg, default=str))
