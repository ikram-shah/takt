# make_sim_v3.py — write the sealed v3 SIMULATION test + its good-only calibration pool straight into runs/g4/sealed_v3/. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, os, json, hashlib, numpy as np
sys.path.insert(0, "experiments/plateau/sim"); from insertion_sim_v3 import generate
os.makedirs("runs/g4/sealed_v3", exist_ok=True); man = {}
for split, fn in (("sealed_test3", "sim_v3_test.npz"), ("calib_high", "sim_v3_calib_good_high.npz")):
    d = generate(split); p = f"runs/g4/sealed_v3/{fn}"; np.savez_compressed(p, **d); man[fn] = hashlib.sha256(open(p, "rb").read()).hexdigest()
json.dump(man, open("runs/g4/sealed_v3/SIM_MANIFEST.json", "w"), indent=1)
with open("experiments/EXAM.md", "a") as f:
    f.write("\n## Plateau v3 sealed SIMULATION test + good-only calibration pool (2026-12-08)\n\n" + "\n".join(f"- `runs/g4/sealed_v3/{k}` sha256 `{v}`" for k, v in man.items()) +
            "\n\nRead only by `experiments/plateau/final_sealed_run_v3.py`, once; `experiments/plateau/check_seal_v3.py` fails otherwise.\n")
print("sealed v3 sim written", man)
