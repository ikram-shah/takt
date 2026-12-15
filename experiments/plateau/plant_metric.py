# plant_metric.py <round> — bad parts escaping per 1,000 steps after Takt's retry + second check, measured on REAL REASSEMBLE part chains
# with the observed retry outcomes and their real flags (definition locked in DECISIONS.md 2026-12-08). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, numpy as np
RN = sys.argv[1]
exec(open("experiments/goal04/g4lib.py").read())
z = np.load(f"{ROOT}/plateau_v2/{RN}_R_flags.npz"); rows = z["rows"]
def metric(flag_of):
    """flag_of: dict row -> bool. Returns per-chain tallies."""
    ch = CHAIN[rows]; out = {}
    for c in np.unique(ch):
        m = rows[ch == c]; m = m[np.argsort(SEGI[m])]; T = dict(steps=len(m), escapes_lo=0, escapes_hi=0, recovered=0, held=0, no_retry=0, false_stops=0, failures=0)
        for k, r in enumerate(m):
            f = flag_of[r]
            if Y[r] == 0: T["false_stops"] += int(f); continue
            T["failures"] += 1
            if not f:
                if not any(flag_of[x] for x in m[k + 1:]): T["escapes_lo"] += 1; T["escapes_hi"] += 1      # never flagged in its chain
                continue
            nxt = [x for x in m[k + 1:] if VERB[x] == VERB[r]]                                           # Takt's retry = the observed next attempt
            if not nxt: T["no_retry"] += 1; T["escapes_hi"] += 1; continue                                # unknown retry outcome: both bounds
            x = nxt[0]
            if Y[x] == 0: T["recovered"] += 1
            elif flag_of[x]: T["held"] += 1
            else: T["escapes_lo"] += 1; T["escapes_hi"] += 1
        out[c] = T
    return out
res = {}
for lbl, key in (("1%", "f1"), ("5%", "f5")):
    fl = dict(zip(rows, z[key])); per = metric(fl); keys = list(per)
    tot = {k: sum(per[c][k] for c in keys) for k in per[keys[0]]}
    r = np.random.default_rng(0); bl, bh = [], []
    for _ in range(2000):
        s = r.choice(keys, len(keys)); st = sum(per[c]["steps"] for c in s)
        bl.append(1000 * sum(per[c]["escapes_lo"] for c in s) / st); bh.append(1000 * sum(per[c]["escapes_hi"] for c in s) / st)
    res[lbl] = dict(**tot, escapes_per_1000_lo=1000 * tot["escapes_lo"] / tot["steps"], escapes_per_1000_hi=1000 * tot["escapes_hi"] / tot["steps"],
                    ci_lo=[float(np.quantile(bl, .025)), float(np.quantile(bl, .975))], ci_hi=[float(np.quantile(bh, .025)), float(np.quantile(bh, .975))],
                    no_checker_per_1000=1000 * tot["failures"] / tot["steps"], false_stops_per_1000=1000 * tot["false_stops"] / tot["steps"])
    print(RN, lbl, {k: (round(v, 1) if isinstance(v, float) else v) for k, v in res[lbl].items() if not k.startswith("ci")}, "CI", [round(x, 1) for x in res[lbl]["ci_lo"]], [round(x, 1) for x in res[lbl]["ci_hi"]])
json.dump(res, open(f"{ROOT}/plateau_v2/{RN}_plant.json", "w"), indent=1, default=float)
