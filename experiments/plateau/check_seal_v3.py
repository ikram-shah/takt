# check_seal_v3.py — fails (exit 1) if the plateau v2 seal is broken. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import hashlib, json, os, glob, sys
D = "runs/g4/sealed_v3"
ALLOWED = {"experiments/plateau/final_sealed_run_v3.py", "experiments/plateau/check_seal_v3.py", "experiments/plateau/fetch_sealed_v3.py",
           "experiments/plateau/sim/make_sim_v3.py", "experiments/plateau/sim/insertion_sim_v3.py"}
bad = [p for p in glob.glob("experiments/**/*.py", recursive=True) + glob.glob("scripts/**/*.py", recursive=True)
       if p not in ALLOWED and any(k in open(p).read() for k in ("sealed_v3", "sim_v3_test", "sim_v3_calib"))]
for mf in ("MANIFEST.json", "SIM_MANIFEST.json"):
    if os.path.exists(f"{D}/{mf}"):
        m = json.load(open(f"{D}/{mf}")); files = m.get("files", m)
        for f, h in files.items():
            if hashlib.sha256(open(f"{D}/{f}", "rb").read()).hexdigest() != h: bad.append(f"hash changed: {f}")
if os.path.exists(f"{D}/FINAL_RUN.done"): print("note: the v2 final sealed run has happened")
print("SEAL v3 OK" if not bad else "SEAL v3 BROKEN: " + "; ".join(bad)); sys.exit(1 if bad else 0)
