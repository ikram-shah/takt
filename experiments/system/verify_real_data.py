# verify_real_data.py — round 6 (2026-12-11): recompute every number in evidence/REAL_DATA.md (commit 6472061) from the files, not the
# text, and compare. Sealed files are only HASHED (SHA-256 vs SEALED_MANIFEST.json / EXAM.md); nothing is scored, nothing retrained.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, glob, hashlib, re
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, data
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
CHK = []; V = {}
def check(name, got, claimed):
    ok = (got == claimed); CHK.append(dict(item=name, from_files=got, in_doc=claimed, match=ok)); return got
MAN = json.load(open("experiments/system/splits/SEALED_MANIFEST.json"))
def split_counts(ds):
    z = np.load(data.cache_path(ds)); y = z["y"].astype(bool); g = z["group"]; sp = json.load(open(f"experiments/system/splits/{ds.replace(':', '_')}.json"))
    s, v = np.isin(g, sp["search"]), np.isin(g, sp["validation"]); m = MAN[ds]; zs = np.load(m["file"]); ys = zs["y"].astype(bool)
    return dict(n=int(len(y) + len(ys)), fail=int(y.sum() + ys.sum()), dev=(int(s.sum()), int(y[s].sum())), val=(int(v.sum()), int(y[v].sum())),
                sealed=(int(len(ys)), int(ys.sum())), sealed_sha_ok=(sha(m["file"]) == m["sha256"]), groups=set(g) | set(zs["group"]))
def opened(ds):
    k = ds.replace(":", "_"); return sorted(os.path.basename(p) for p in glob.glob(f"runs/system/sealed/{k}.DONE") + glob.glob(f"runs/system/sealed/{k}__*.DONE"))
# ---------------- REASSEMBLE
M = pd.concat([pd.read_csv(p) for p in glob.glob("runs/g4/seq/*.csv") if open(p).read().strip()], ignore_index=True)
c = split_counts("reassemble")
check("REASSEMBLE recordings", int(M.file.nunique()), 149); check("REASSEMBLE segments extracted", int(len(M)), 4847)
check("REASSEMBLE segments used (excl. locked test)", c["n"], 4586); check("REASSEMBLE locked test segments", int(len(M)) - c["n"], 261)
check("REASSEMBLE failures / successes", (c["fail"], c["n"] - c["fail"]), (474, 4112))
check("REASSEMBLE dev/val/sealed", (c["dev"], c["val"], c["sealed"]), ((2712, 273), (896, 82), (978, 119)))
V["reassemble"] = c
# ---------------- HSR + Kinova
H = {s: np.load(f"runs/g4/handover/{s}.npz", allow_pickle=True) for s in ("train", "val", "test")}
hsr = sum(int((H[s]["robot"] == "Toyota HSR").sum()) for s in H); hf = sum(int(((H[s]["robot"] == "Toyota HSR") & (H[s]["outcome"] != 0)).sum()) for s in H)
kin = sum(int((H[s]["robot"] == "Kinova Gen3").sum()) for s in H); kf = sum(int(((H[s]["robot"] == "Kinova Gen3") & (H[s]["outcome"] != 0)).sum()) for s in H)
c = split_counts("hsr"); check("HSR trials", hsr, 445); check("HSR failures / successes", (hf, hsr - hf), (326, 119)); check("HSR trials in system splits", c["n"], 445)
check("HSR dev/val/sealed", (c["dev"], c["val"], c["sealed"]), ((267, 196), (89, 65), (89, 65))); check("Kinova trials", kin, 144); check("Kinova failures / successes", (kf, kin - kf), (107, 37))
V["hsr"] = c
# ---------------- DROID system labs
DOC = {"CLVR": (866, 433, 433, (546, 278), (231, 113), (89, 42)), "RAIL": (3961, 2959, 1002, (2298, 1733), (955, 769), (708, 457)),
       "TRI": (2756, 1756, 1000, (1696, 1111), (489, 314), (571, 331)), "RPL": (1176, 581, 595, (1017, 524), (115, 40), (44, 17)),
       "IRIS": (433, 217, 216, (242, 137), (123, 41), (68, 39)), "PennPAL": (206, 103, 103, (148, 85), (18, 3), (40, 15)), "GuptaLab": (374, 186, 188, (145, 82), (210, 93), (19, 11))}
droid_sys = 0
for lab, (n, f, s_, dv, vl, sl) in DOC.items():
    z = np.load(f"runs/g4/cells_all/{lab}.npz"); y = ~z["success"].astype(bool); c = split_counts(f"droid:{lab}"); droid_sys += int(len(y))
    check(f"DROID {lab} episodes / failures / successes", (int(len(y)), int(y.sum()), int((~y).sum())), (n, f, s_))
    check(f"DROID {lab} episodes in system splits", c["n"], n); check(f"DROID {lab} dev/val/sealed", (c["dev"], c["val"], c["sealed"]), (dv, vl, sl)); V[f"droid:{lab}"] = c
check("DROID system-lab episodes", droid_sys, 9772)
# ---------------- earlier DROID seals
E = open("experiments/EXAM.md").read(); ex = np.load("runs/g4/exam/droid.npz", allow_pickle=True)
earlier = {"exam": (len(ex["path"]), None)}
for p in sorted(glob.glob("runs/g4/sealed/*.npz")) + sorted(glob.glob("runs/g4/sealed_v2/*.npz")) + sorted(glob.glob("runs/g4/sealed_v3/*.npz")):
    if "sim" in p: continue
    z = np.load(p); y = ~z["success"].astype(bool); earlier[p.split("/")[-2] + "/" + os.path.basename(p)[:-4]] = (int(len(y)), int(y.sum()), sha(p) in E)
ex_fail = int(sum(1 for r, pth in zip(ex["role"], ex["path"]) if "/failure/" in str(pth)))
check("DROID exam episodes", len(ex["path"]), 1400); check("DROID exam failures (from paths)", ex_fail, 600)
n_earlier = len(ex["path"]) + sum(v[0] for k, v in earlier.items() if k != "exam"); f_earlier = ex_fail + sum(v[1] for k, v in earlier.items() if k != "exam")
check("DROID earlier-seal episodes", n_earlier, 11812); check("DROID earlier-seal failures / successes", (f_earlier, n_earlier - f_earlier), (6018, 5794))
check("DROID earlier seals v1-v3 SHA in EXAM.md", all(v[2] for k, v in earlier.items() if k != "exam"), True)
# ---------------- CRIA, UR5-Fail, placement
c = split_counts("cria"); check("CRIA episodes / failures / successes", (c["n"], c["fail"], c["n"] - c["fail"]), (600, 344, 256)); V["cria"] = c
c2 = split_counts("cria_lto"); V["cria_lto"] = c2
c = split_counts("ur5fail"); check("UR5-Fail subtasks / failures / successes", (c["n"], c["fail"], c["n"] - c["fail"]), (131, 68, 63))
ep = {"/".join(r.split("/")[:2]) for r in list(np.load(data.cache_path("ur5fail"))["rowid"]) + list(np.load(MAN["ur5fail"]["file"])["rowid"])}
check("UR5-Fail episodes (taskvar/episode)", len(ep), 55)   # doc at 6472061 said 44 (working cache only); corrected; V["ur5fail"] = c
pz = np.load("runs/system/raw/hsr_place/feats.npz"); check("placement trials / failures / successes", (int(len(pz["y"])), int(pz["y"].sum()), int((pz["y"] == 0).sum())), (121, 60, 61))
# ---------------- total runs
total = 149 + hsr + kin + droid_sys + n_earlier + 600 + len(ep) + int(len(pz["y"]))
check("TOTAL real recorded runs", total, 23098)   # doc at 6472061 said 23,087; corrected
# ---------------- sealed SHA + openings
SH = {k: dict(sha_ok=(sha(v["file"]) == v["sha256"]), opened=opened(k) if not k.startswith("sim") else "SIMULATION") for k, v in MAN.items()}
check("every sealed file SHA matches SEALED_MANIFEST", all(v["sha_ok"] for v in SH.values()), True)
# ---------------- three-way (from the result files written when the rule was applied)
TW = json.load(open("experiments/system/reports/sealed_threeway/summary.json")); per = {}
for ds, r in TW["per_dataset"].items():
    a, b, cc = r["failures_let_through_as_good"], r["decided"], r["correct_among_decided"]
    check(f"{ds} three-way: sealed failures == split file", (r["sealed_rows"], r["sealed_failures"]), V[ds]["sealed"])
    check(f"{ds} three-way: Wilson CI recomputes", a[2], core.wilson(a[0], a[1]))
    check(f"{ds} three-way thresholds == frozen step2", (r["t_pass"], r["t_fail"]), tuple(json.load(open("runs/system/checker_review/step2.json"))[ds]["operating_point"][k] for k in ("t_pass", "t_fail")))
    per[ds] = dict(sealed_failures=a[1], let_through=a, decided=b, to_person=[b[1] - b[0], b[1]], correct=cc)
T = TW["total"]; check("three-way total let through", (T["let_through"][0], T["let_through"][1]), (9, 1085)); check("three-way total decided", (T["decided"][0], T["decided"][1]), (934, 2587))
check("three-way total correct among decided", (T["correct_among_decided"][0], T["correct_among_decided"][1]), (914, 934))
# opening count after the three-way pass (round 6 forbids any further opening)
check("HSR sealed opened", opened("hsr"), ["hsr.DONE", "hsr__threeway.DONE"])
for lab in ("CLVR", "RAIL", "RPL", "TRI"): check(f"DROID {lab} sealed opened", opened(f"droid:{lab}"), [f"droid_{lab}.DONE", f"droid_{lab}__threeway.DONE"])
check("REASSEMBLE sealed opened", opened("reassemble"), ["reassemble__threeway.DONE"])
# binary sealed results quoted in the doc
for k, (cl, nf, fl, ng) in {"hsr": (40, 65, 1, 24), "droid_CLVR": (15, 42, 0, 47), "droid_RAIL": (133, 457, 0, 251), "droid_RPL": (6, 17, 0, 27), "droid_TRI": (60, 331, 1, 240)}.items():
    j = json.load(open(f"experiments/system/reports/sealed/{k}.json"))["1%"]; check(f"{k} binary sealed", (j["caught"], j["n_fail"], j["flagged"], j["n_good"]), (cl, nf, fl, ng))
bad = [c for c in CHK if not c["match"]]
json.dump(dict(checks=CHK, mismatches=bad, sealed=SH, per_dataset_threeway=per, total_threeway=T), open("experiments/system/reports/verify_real_data.json", "w"), indent=1, default=str)
print(len(CHK), "checks,", len(bad), "mismatches")
for c in bad: print("MISMATCH", c["item"], "files:", c["from_files"], "doc:", c["in_doc"])
