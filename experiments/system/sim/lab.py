# lab.py build — SIMULATION sensor-lab dataset for the runner (dataset name "sim"). SIMULATION, not physics.
# Seen types (frozen generator): half_seated, misaligned, dropped, jammed, slip. Held-out types (heldout_types.py, written by a
# separate agent from published taxonomies) are put ONLY in the validation and sealed splits, never in search.
# Blocks: robot (12-channel trace stats), tap (verify tap stats), cam (part camera). Noise cells low/mid/high mixed.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, sys, json, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, ".."), os.path.join(HERE, "..", "..", "plateau", "sim")]
import insertion_sim as IS, heldout_types as HT, sensors as S, splits, data
SEEN = ["half_seated", "misaligned", "dropped", "jammed", "slip"]; BLOCK = 20

def gen(rng, modes, n, tag):
    X, TP, CM, D, MO, NZ = [], [], [], [], [], []
    for i in range(n):
        m = modes[i]; nz = ["low", "mid", "high"][rng.integers(3)]
        if m in HT.MODES: x, d, st = HT.cycle(rng, m, nz)
        else: x, d = IS.cycle(rng, m, nz); st = S.base_state(rng, m)
        X.append(x); D.append(d); TP.append(S.tap(rng, st, nz)); CM.append(S.cam(rng, st, nz)); MO.append(m); NZ.append(nz)
    X = np.stack(X); robot = np.hstack([S.trace_stats(X), np.array(D, np.float32)[:, None]])
    return dict(robot=robot, tap=S.trace_stats(np.stack(TP)), cam=np.stack(CM)), np.array(MO), np.array(NZ)

def build(n_seen=15000, n_held_per=300, seed=31337):
    rng = np.random.default_rng(seed); nf = int(0.2 * n_seen)
    modes = np.array(["success"] * (n_seen - nf) + [SEEN[i % len(SEEN)] for i in range(nf)]); rng.shuffle(modes)
    B, mo, nz = gen(rng, modes, n_seen, "seen"); grp = np.array([f"S{i // BLOCK:05d}" for i in range(n_seen)])
    hm = np.array([m for m in HT.MODES for _ in range(n_held_per)] + ["success"] * (len(HT.MODES) * n_held_per)); rng.shuffle(hm)
    B2, mo2, nz2 = gen(rng, hm, len(hm), "held"); hg = np.array([f"H{i // BLOCK:05d}" for i in range(len(hm))])
    ug = np.unique(grp); rng.shuffle(ug); a, b = int(0.6 * len(ug)), int(0.8 * len(ug)); uh = np.unique(hg); rng.shuffle(uh); h = len(uh) // 2
    sp = dict(dataset="sim", seed=seed, frac=[0.6, 0.2, 0.2], created=time.ctime(), note="SIMULATION; held-out-type groups (H*) only in validation and sealed",
              search=sorted(ug[:a].tolist()), validation=sorted(ug[a:b].tolist() + uh[:h].tolist()), sealed=sorted(ug[b:].tolist() + uh[h:].tolist()))
    sp["sha"] = {k: splits._h(sp[k]) for k in ("search", "validation", "sealed")}
    os.makedirs(splits.SPLIT_DIR, exist_ok=True)
    if os.path.exists(splits.path("sim")): sp = json.load(open(splits.path("sim"))); splits.verify("sim", sp)
    else: json.dump(sp, open(splits.path("sim"), "w"), indent=0)
    G = np.concatenate([grp, hg]); MO = np.concatenate([mo, mo2]); NZ = np.concatenate([nz, nz2])
    BB = {k: np.vstack([B[k], B2[k]]) for k in B}; y = (MO != "success").astype(np.int8)
    ft = np.array([("heldout:" + m) if m in HT.MODES else m for m in MO])
    meta = dict(y=y, ftype=ft, group=G, task=NZ, rowid=np.array([f"sim{i}" for i in range(len(y))]))
    seal = np.isin(G, sp["sealed"]); keep = ~seal
    assert not np.isin(G[np.char.startswith(ft.astype(str), "heldout")], sp["search"]).any(), "held-out type in search"
    os.makedirs(data.CACHE, exist_ok=True); os.makedirs(data.SEALED, exist_ok=True)
    np.savez_compressed(data.cache_path("sim"), **{k: v[keep] for k, v in meta.items()}, **{f"B_{k}": v[keep] for k, v in BB.items()})
    p = f"{data.SEALED}/sim.npz"
    if not os.path.exists(p):
        np.savez_compressed(p, **{k: v[seal] for k, v in meta.items()}, **{f"B_{k}": v[seal] for k, v in BB.items()})
        man = json.load(open(data.SEALED_MAN)) if os.path.exists(data.SEALED_MAN) else {}
        man["sim"] = dict(file=p, sha256=data.sha_file(p), rows=int(seal.sum()), failures=int(y[seal].sum()), label="SIMULATION"); json.dump(man, open(data.SEALED_MAN, "w"), indent=1)
    print("SIMULATION sim rows", int(keep.sum()), "failures", int(y[keep].sum()), "| sealed", int(seal.sum()), "| types", dict(zip(*np.unique(ft[keep & (y == 1)], return_counts=True))), flush=True)

def build_fresh_sealed(seed=47110, n_seen=6000, n_held_per=200):
    """a FRESH sealed SIMULATION set (new seed), written once and hashed; used only by sealed_run.py <ds> sim_fresh"""
    p = f"{data.SEALED}/sim_fresh.npz"; assert not os.path.exists(p), "sim_fresh already exists"
    rng = np.random.default_rng(seed); nf = int(0.2 * n_seen)
    modes = np.array(["success"] * (n_seen - nf) + [SEEN[i % len(SEEN)] for i in range(nf)] + [m for m in HT.MODES for _ in range(n_held_per)] + ["success"] * (len(HT.MODES) * n_held_per)); rng.shuffle(modes)
    B, mo, nz = gen(rng, modes, len(modes), "fresh"); y = (mo != "success").astype(np.int8); ft = np.array([("heldout:" + m) if m in HT.MODES else m for m in mo])
    np.savez_compressed(p, y=y, ftype=ft, group=np.array([f"F{i // BLOCK:05d}" for i in range(len(y))]), task=nz, rowid=np.array([f"fresh{i}" for i in range(len(y))]), **{f"B_{k}": v for k, v in B.items()})
    man = json.load(open(data.SEALED_MAN)); man["sim_fresh"] = dict(file=p, sha256=data.sha_file(p), rows=int(len(y)), failures=int(y.sum()), label="SIMULATION, fresh seed 47110"); json.dump(man, open(data.SEALED_MAN, "w"), indent=1)
    print("SIMULATION sim_fresh sealed rows", len(y), "failures", int(y.sum()), "sha", man["sim_fresh"]["sha256"][:16])

if __name__ == "__main__": build_fresh_sealed() if sys.argv[1:] == ["fresh"] else build()
