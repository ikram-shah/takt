"""Goal 03 analysis: rescue rates, finished parts per 100 attempts, scrap avoided, completion vs task length.

Reads runs/goal03/study/*.jsonl (resumable shards) and experiments/goal03_calibration.json; writes
experiments/goal03_recovery_tables.md and experiments/goal03_recovery_summary.json. Re-run any time; it
reports whatever has been collected so far (episode counts are printed per task).

Definitions (experiments/goal03_protocol.md, plus the production view added on 2026-12-06):
  rescued                 first failure's segment goal re-achieved, or the task completed, within the arm
  finished per 100        tasks completed per 100 attempts (attempt = episode), within the standard horizon
                          and within the extended limit; episodes without a failure count for every arm
  scrap per 100           attempts NOT finished by the end of the arm, per 100. HOLD_SAFE stops count as scrap
                          (no credit is taken for parts an operator might rework)
  scrap avoided per 100   control scrap - strategy scrap (negative = more scrap than doing nothing)
Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

ARMS = ("control", "plain", "adaptive")
TUNING = {"aloha:insertion", "aloha:transfer_cube", "metaworld:pick-place-v3"}


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0.0, c - h), min(1.0, c + h))


def mcnemar_exact(b: int, c: int) -> float:
    """two-sided exact McNemar p-value for discordant pairs b (A only) and c (B only)"""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def load():
    by_task = defaultdict(list)
    for f in sorted(Path("runs/goal03/study").glob("*.jsonl")):
        for line in f.open():
            if line.strip():
                r = json.loads(line)
                by_task[r["task"]].append(r)
    for t in by_task:   # dedupe by seed (a seed can only be in one shard, but be safe)
        by_task[t] = list({r["seed"]: r for r in by_task[t]}.values())
    return by_task


def arm_view(r: dict, arm: str):
    """(failed, rescued, finished_std, finished_ext, outcome) for one episode under one arm"""
    if r["fail_seg"] is None:
        ok = r["success_t"] is not None
        return False, None, bool(r["complete_std"]), ok, "complete" if ok else "limit"
    a = r["arms"][arm]
    return True, bool(a["rescued"]), bool(a["complete_std"]), a["outcome"] == "complete", a["outcome"]


def summarize(eps: list) -> dict:
    out = {"episodes": len(eps), "failed": sum(r["fail_seg"] is not None for r in eps)}
    for arm in ARMS:
        v = [arm_view(r, arm) for r in eps]
        resc = [x[1] for x in v if x[0]]
        fin_std = sum(x[2] for x in v)
        fin_ext = sum(x[3] for x in v)
        n = len(v)
        out[arm] = {
            "rescued": sum(resc), "rescue": wilson(sum(resc), len(resc)),
            "finished_std": fin_std, "finished_ext": fin_ext,
            "finished_std_per100": 100 * fin_std / n if n else float("nan"),
            "finished_ext_per100": 100 * fin_ext / n if n else float("nan"),
            "finished_std_ci": wilson(fin_std, n), "finished_ext_ci": wilson(fin_ext, n),
            "scrap_ext_per100": 100 * (n - fin_ext) / n if n else float("nan"),
            "scrap_std_per100": 100 * (n - fin_std) / n if n else float("nan"),
            "hold_safe": sum(x[4] == "hold_safe" for x in v),
        }
    for arm in ("plain", "adaptive"):
        out[arm]["scrap_avoided_ext_per100"] = out["control"]["scrap_ext_per100"] - out[arm]["scrap_ext_per100"]
        out[arm]["scrap_avoided_std_per100"] = out["control"]["scrap_std_per100"] - out[arm]["scrap_std_per100"]
    out["control"]["scrap_avoided_ext_per100"] = out["control"]["scrap_avoided_std_per100"] = 0.0
    failed = [r for r in eps if r["fail_seg"] is not None]
    for a, b in (("adaptive", "control"), ("adaptive", "plain"), ("plain", "control")):
        ra = [bool(r["arms"][a]["rescued"]) for r in failed]
        rb = [bool(r["arms"][b]["rescued"]) for r in failed]
        only_a = sum(x and not y for x, y in zip(ra, rb))
        only_b = sum(y and not x for x, y in zip(ra, rb))
        out[f"{a}_vs_{b}"] = {"only_" + a: only_a, "only_" + b: only_b, "p": mcnemar_exact(only_a, only_b)}
    return out


def pct(ci):
    p, lo, hi = ci
    return "–" if math.isnan(p) else f"{100 * p:.1f}% [{100 * lo:.1f}–{100 * hi:.1f}]"


def main():
    by_task = load()
    cal = json.load(open("experiments/goal03_calibration.json")) if Path("experiments/goal03_calibration.json").exists() else {}
    res = {t: summarize(e) for t, e in sorted(by_task.items())}
    groups = {"tuning (pooled)": [t for t in res if t in TUNING], "held-out (pooled)": [t for t in res if t not in TUNING]}
    for g, ts in groups.items():
        if ts:
            res[g] = summarize([r for t in ts for r in by_task[t]])
    L = ["# Goal 03 recovery study: tables (generated by takt/sim/goal03_analyze.py)", "",
         "Rescue = the first failure's segment goal is re-achieved, or the task completes. Wilson 95% CIs. "
         "p = exact McNemar on the same failures (paired arms).", "",
         "## Failures rescued", "",
         "| task | set | episodes | with a failure | control | plain | adaptive | adaptive vs control (only A / only C, p) | adaptive vs plain (p) |",
         "|---|---|---|---|---|---|---|---|---|"]
    for t, s in res.items():
        kind = "group" if "pooled" in t else ("tuning" if t in TUNING else "held-out")
        ac, ap = s["adaptive_vs_control"], s["adaptive_vs_plain"]
        L.append(f"| {t} | {kind} | {s['episodes']} | {s['failed']} | {pct(s['control']['rescue'])} | {pct(s['plain']['rescue'])} | "
                 f"{pct(s['adaptive']['rescue'])} | {ac['only_adaptive']} / {ac['only_control']}, p={ac['p']:.2g} | p={ap['p']:.2g} |")
    L += ["", "## Finished parts per 100 attempts, and scrap avoided", "",
          "An attempt is one episode. A part is finished when the task completes. Scrap means not finished by the end, "
          "and HOLD_SAFE stops count as scrap: no credit is taken for rework. Scrap avoided is relative to control "
          "(negative = more scrap). Std = within the standard horizon (ALOHA 400 / MetaWorld 500 steps); "
          "ext = within the extended limit (2×).", "",
          "| task | set | control finished/100 (std · ext) | plain finished/100 (std · ext) | adaptive finished/100 (std · ext) | "
          "plain scrap avoided/100 (std · ext) | adaptive scrap avoided/100 (std · ext) |",
          "|---|---|---|---|---|---|---|"]
    for t, s in res.items():
        kind = "group" if "pooled" in t else ("tuning" if t in TUNING else "held-out")
        f = lambda a: f"{s[a]['finished_std_per100']:.1f} · {s[a]['finished_ext_per100']:.1f}"  # noqa: E731
        g = lambda a: f"{s[a]['scrap_avoided_std_per100']:+.1f} · {s[a]['scrap_avoided_ext_per100']:+.1f}"  # noqa: E731
        L.append(f"| {t} | {kind} | {f('control')} | {f('plain')} | {f('adaptive')} | {g('plain')} | {g('adaptive')} |")
    L += ["", "## Completion vs task length", "",
          "Task length = median successful calibration episode length in steps (ALOHA: Day 1 ground-truth runs not "
          "re-measured here, shown as segment count only). Gain = adaptive − control finished/100 within the "
          "extended limit.", "",
          "| task | segments | median success length (steps) | control finished/100 (ext) | adaptive finished/100 (ext) | gain |",
          "|---|---|---|---|---|---|"]
    for t, s in res.items():
        if "pooled" in t:
            continue
        name = t.split(":", 1)[1]
        c = cal.get(name, {})
        segs = len(c.get("segments", by_task[t][0]["segments"]))
        ln = c.get("median_success_len")
        L.append(f"| {t} | {segs} | {'' if ln is None else int(ln)} | {s['control']['finished_ext_per100']:.1f} | "
                 f"{s['adaptive']['finished_ext_per100']:.1f} | {s['adaptive']['finished_ext_per100'] - s['control']['finished_ext_per100']:+.1f} |")
    L += ["", "## How failed episodes end (horizon check)", "",
          "Among episodes with a failure: how each arm ended. `limit` = ran out of the extended step limit while still "
          "working; `hold_safe` = the supervisor stopped (failed retry). Median failure step vs the standard horizon "
          "shows how much room a retry had.", "",
          "| task | failures | median failure step (std horizon) | control complete/limit | plain complete/hold/limit | adaptive complete/hold/limit |",
          "|---|---|---|---|---|---|"]
    for t in sorted(by_task):
        fl = [r for r in by_task[t] if r["fail_seg"] is not None]
        if not fl:
            continue
        std = 400 if t.startswith("aloha") else 500
        med = sorted(r["fail_t"] for r in fl)[len(fl) // 2]
        def oc(arm):
            c = {"complete": 0, "hold_safe": 0, "limit": 0}
            for r in fl:
                c[r["arms"][arm]["outcome"]] = c.get(r["arms"][arm]["outcome"], 0) + 1
            return c
        c0, c1, c2 = oc("control"), oc("plain"), oc("adaptive")
        L.append(f"| {t} | {len(fl)} | {med} ({std}) | {c0['complete']}/{c0['limit']} | {c1['complete']}/{c1['hold_safe']}/{c1['limit']} | "
                 f"{c2['complete']}/{c2['hold_safe']}/{c2['limit']} |")
    total = sum(len(e) for e in by_task.values())
    L += ["", f"Total study episodes so far: **{total}**."]
    Path("experiments/goal03_recovery_tables.md").write_text("\n".join(L) + "\n")
    json.dump(res, open("experiments/goal03_recovery_summary.json", "w"), indent=1, default=float)
    print("\n".join(L))


if __name__ == "__main__":
    main()
