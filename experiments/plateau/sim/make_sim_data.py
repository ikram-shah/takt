# make_sim_data.py — generate the frozen sim's dev set and the sealed sim test (SIMULATION). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, os, json, hashlib, numpy as np
sys.path.insert(0, "experiments/plateau/sim"); from insertion_sim import generate
os.makedirs("runs/g4/sim", exist_ok=True); os.makedirs("runs/g4/sealed", exist_ok=True)
d = generate("dev"); np.savez_compressed("runs/g4/sim/dev.npz", **d)
print("dev", d["X"].shape, "failures", int(d["fail"].sum()), {m: int((d["mode"] == m).sum()) for m in np.unique(d["mode"])})
t = generate("sealed_test"); p = "runs/g4/sealed/sim_test.npz"; np.savez_compressed(p, **t)   # written straight to the sealed folder
h = hashlib.sha256(open(p, "rb").read()).hexdigest()
mp = "runs/g4/sealed/MANIFEST.json"; man = json.load(open(mp)) if os.path.exists(mp) else {"files": {}, "episode_lists": {}, "n_episodes": {}}
man["files"]["sim_test.npz"] = h; man["n_episodes"]["sim_test"] = int(len(t["fail"])); json.dump(man, open(mp, "w"), indent=1)
with open("experiments/EXAM.md", "a") as f:
    f.write(f"\n## Plateau sealed SIMULATION test (lane B, 2026-12-07)\n\n10,000 cycles from the frozen generator `experiments/plateau/sim/insertion_sim.py` (seed 9009; all five failure types incl. held-out jammed and slip; held-out noise level high). "
            f"File `runs/g4/sealed/sim_test.npz`, sha256 `{h}`. Read only by `experiments/plateau/final_sealed_run.py`, once.\n")
print("sealed sim test written; sha256", h)   # counts of the sealed set are NOT printed (not looked at)
