# probe_lib_meta.py — light helpers shared by the probe scripts (no data loading). Copied from goal04 extract_local.py / g4lib.py.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import re
import numpy as np
VERBS = ["pick", "insert", "remove", "place"]
STOP = {"the","a","an","up","from","into","in","on","onto","to","out","of","board","it","and","then","now","i","will","am","going"}
def parse(text):
    t = re.sub(r"[^a-z0-9 ]", " ", str(text).lower())
    verb = next((v for v in VERBS if re.search(rf"\b{v}", t)), "other")
    obj = " ".join(w for w in t.split() if w not in STOP and not any(w.startswith(v) for v in VERBS))
    return verb, obj or "?"
def as_str(v):
    v = v[()] if hasattr(v, "shape") or hasattr(v, "dtype") else v
    if isinstance(v, np.ndarray): v = v.tolist()
    if isinstance(v, (list, tuple)) and len(v) == 1: v = v[0]
    return v.decode() if isinstance(v, bytes) else str(v)
def as_scalar(v):
    v = v[()]
    if isinstance(v, np.ndarray): v = v.reshape(-1)[0]
    if isinstance(v, bytes): v = v.decode()
    if isinstance(v, str): return v.strip().lower() in ("true", "1", "yes")
    return float(v)
def align_units(t, ts):
    lo, hi = ts.min(), ts.max()
    for s in (1, 1e-9, 1e-6, 1e-3, 1e3, 1e6, 1e9):
        if lo - 1 <= t * s <= hi + 1: return t * s
    return None
