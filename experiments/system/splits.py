# splits.py — search 60 / validation 20 / sealed 20 by group (the leak unit), seeded, hash-locked; validation-look ledger.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import os, json, hashlib, time
import numpy as np

SPLIT_DIR = "experiments/system/splits"          # committed: group lists + hashes (no data)
LOOKS = "runs/system/looks.jsonl"
SEED = 20261207; FRAC = (0.6, 0.2, 0.2); MAX_LOOKS = 3

def _h(groups): return hashlib.sha256("\n".join(sorted(map(str, groups))).encode()).hexdigest()

def path(ds): return f"{SPLIT_DIR}/{ds.replace(':', '_')}.json"

def make(ds, group, y):
    """Create once; afterwards only verify. Stratified by whether a group holds any failure, so each split gets failures."""
    os.makedirs(SPLIT_DIR, exist_ok=True); p = path(ds)
    ug = np.unique(group)
    if os.path.exists(p):
        sp = json.load(open(p)); verify(ds, sp)
        assert set(sp["search"]) | set(sp["validation"]) | set(sp["sealed"]) == set(map(str, ug)), f"{ds}: groups changed since the split was made"
        return sp
    has_f = {g: bool(y[group == g].any()) for g in ug}; r = np.random.default_rng(SEED); out = {"search": [], "validation": [], "sealed": []}
    for flag in (True, False):
        gs = np.array([g for g in ug if has_f[g] == flag]); r.shuffle(gs); n = len(gs); a, b = int(round(n * FRAC[0])), int(round(n * (FRAC[0] + FRAC[1])))
        out["search"] += gs[:a].tolist(); out["validation"] += gs[a:b].tolist(); out["sealed"] += gs[b:].tolist()
    sp = dict(dataset=ds, seed=SEED, frac=FRAC, created=time.ctime(), **{k: sorted(v) for k, v in out.items()}, sha={k: _h(v) for k, v in out.items()})
    json.dump(sp, open(p, "w"), indent=0); verify(ds, sp); return sp

def verify(ds, sp):
    for k in ("search", "validation", "sealed"): assert _h(sp[k]) == sp["sha"][k], f"{ds}: split '{k}' hash changed"
    s, v, z = map(set, (sp["search"], sp["validation"], sp["sealed"]))
    assert not (s & v) and not (s & z) and not (v & z), f"{ds}: a group sits in two splits"
    return True

def masks(ds, group):
    sp = json.load(open(path(ds))); verify(ds, sp)
    return sp, {k: np.isin(group, sp[k]) for k in ("search", "validation", "sealed")}

def split_sha(ds): return hashlib.sha256(open(path(ds), "rb").read()).hexdigest()

# ------------------------------------------------------------------------------------------------ validation-look ledger
def looks_used(batch, ds):
    if not os.path.exists(LOOKS): return 0
    return sum(1 for l in open(LOOKS) if (j := json.loads(l))["batch"] == batch and j["dataset"] == ds and not j.get("incumbent"))

def log_look(batch, ds, config_sha, incumbent=False):
    if not incumbent: assert looks_used(batch, ds) < MAX_LOOKS, f"{batch}/{ds}: validation look cap ({MAX_LOOKS}) reached"
    os.makedirs(os.path.dirname(LOOKS), exist_ok=True)
    with open(LOOKS, "a") as f: f.write(json.dumps(dict(batch=batch, dataset=ds, config_sha=config_sha, incumbent=incumbent, t=time.time())) + "\n")
