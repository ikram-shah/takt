# check_seal.py — fails (exit 1) if the plateau seal is broken: sealed files changed, or any script other than the
# final runner (and the fetch/seal tooling) references the sealed labs or folder. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import hashlib, json, os, re, subprocess, sys, glob
SEALED_DIR = "runs/g4/sealed"; LABS = ("ILIAD", "IPRL")
ALLOWED = {"experiments/plateau/final_sealed_run.py", "experiments/plateau/check_seal.py", "experiments/plateau/seal_plateau.py",
           "experiments/overnight/fetch_droid_all.py", "experiments/goal06/seal_exam.py", "experiments/overnight/fetch_droid_cells.py",
           "experiments/plateau/sim/make_sim_data.py", "experiments/plateau/sim/insertion_sim.py"}
bad = []
for p in glob.glob("experiments/**/*.py", recursive=True) + glob.glob("scripts/**/*.py", recursive=True):
    if p in ALLOWED: continue
    t = open(p).read()
    if "runs/g4/sealed" in t or "/sealed/" in t or "sim_test" in t or "sealed_test" in t or re.search(r"\b(ILIAD|IPRL)\b", t): bad.append(p)
man = json.load(open(f"{SEALED_DIR}/MANIFEST.json")) if os.path.exists(f"{SEALED_DIR}/MANIFEST.json") else None
if man:
    for f, h in man["files"].items():
        if hashlib.sha256(open(f"{SEALED_DIR}/{f}", "rb").read()).hexdigest() != h: bad.append(f"hash changed: {f}")
if os.path.exists(f"{SEALED_DIR}/FINAL_RUN.done") and "--allow-final" not in sys.argv: print("note: the final sealed run has happened")
for lab in LABS:
    if os.path.exists(f"runs/g4/cells_all/{lab}.npz"): bad.append(f"sealed lab still in cells_all: {lab}")
print("SEAL OK" if not bad else "SEAL BROKEN: " + "; ".join(bad)); sys.exit(1 if bad else 0)
