# make_sim_data_v2.py — SIMULATION v2 dev set + sealed v2 test (written straight to runs/g4/sealed_v2/). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, os, json, hashlib, numpy as np
sys.path.insert(0, "experiments/plateau/sim"); from insertion_sim_v2 import generate
os.makedirs("runs/g4/sim", exist_ok=True); os.makedirs("runs/g4/sealed_v2", exist_ok=True)
d = generate("dev"); np.savez_compressed("runs/g4/sim/dev_v2.npz", **d)
print("dev_v2", d["X"].shape, "failures", int(d["fail"].sum()), {str(m): int((d["mode"] == m).sum()) for m in np.unique(d["mode"])})
t = generate("sealed_test"); p = "runs/g4/sealed_v2/sim_v2_test.npz"; np.savez_compressed(p, **t); h = hashlib.sha256(open(p, "rb").read()).hexdigest()
mp = "runs/g4/sealed_v2/SIM_MANIFEST.json"; json.dump({"sim_v2_test.npz": h}, open(mp, "w"), indent=1)
with open("experiments/EXAM.md", "a") as f:
    f.write(f"\n## Plateau v2 sealed SIMULATION test (2026-12-08)\n\n10,000 cycles, settings `experiments/plateau/sim/insertion_sim_v2.py` (seed 9010; all six types incl. unseen jammed and slip; high noise). File `runs/g4/sealed_v2/sim_v2_test.npz`, sha256 `{h}`. Read only by `experiments/plateau/final_sealed_run_v2.py`, once.\n")
print("sealed v2 sim test written; sha256", h)
