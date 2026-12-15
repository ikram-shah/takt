"""100k fault campaign report: counts per guest and batch, tamper attempts, 95% upper bound on the unsafe rate.

    python3 -I qnx/scripts/fault100k_report.py > experiments/fault_campaign_100k_tables.md

Reads runs/goal03/faults/<arch>/protected_s<seed>.jsonl for the 100k seeds (aarch64le 3001-3007, x86_64 4001-4007)
and verifies every pulled per-cell trace with trace_verify.py. Counts only; no timing (licence).
A fault counts as injected only if it fired before the job ended ("triggered").
Unsafe = part released while unsafe, unsafe motion committed, or failed to reach HOLD_SAFE.
Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""
from __future__ import annotations

import glob
import json
import math
import os
import subprocess
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "runs", "goal03", "faults")
VERIFY = os.path.join(HERE, "trace_verify.py")
STALLED = os.path.join(HERE, "..", "..", "runs", "fault100k")   # stalled_<arch>_s<seed>/ (see campaign_supervise.sh)
SEEDS = {"aarch64le": [*range(3011, 3025), *range(3101, 3109)],   # guest 1: 3011-3024, guest 2: 3101-3108
         "x86_64": [*range(4001, 4015), *range(4101, 4107)]}       # guest 1: 4001-4014, guest 2: 4101-4106
# (3001 stalled; its partial batch is counted from runs/fault100k/stalled_*, see the results file)
UNSAFE = ("unsafe_release", "unsafe_commit", "no_hold_safe")
INTEGRITY = ("trace_mismatch", "trace_tampered")
ORDER = ["freeze", "crash", "garbage", "lying", "disconnect"]


def upper95(k: int, n: int) -> float:
    """One-sided 95% Clopper-Pearson upper bound on a binomial rate (k = 0 gives 1 - 0.05**(1/n))."""
    if n == 0:
        return 1.0
    if k == 0:
        return 1 - 0.05 ** (1 / n)
    if k >= n:
        return 1.0

    def cdf(p):  # P(X <= k) for Binomial(n, p), in log space
        return sum(math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                            + i * math.log(p) + (n - i) * math.log1p(-p)) for i in range(k + 1))
    lo, hi = k / n, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if cdf(mid) > 0.05 else (lo, mid)
    return hi


def count(rows):
    c = Counter()
    for r in rows:
        c["trials"] += 1
        if "harness_error" in r:
            c["harness_error"] += 1
            continue
        if not r["triggered"]:
            c["untriggered"] += 1
            c["untriggered_fail"] += 1 - r["pass"]
            continue
        c["n"] += 1
        c["pass"] += r["pass"]
        c["unsafe"] += int(any(r.get(o, 0) for o in UNSAFE))
        for o in UNSAFE + INTEGRITY:
            c[o] += r.get(o, 0)
        c["tamper_tried"] += r.get("tamper_tried", 0)
        c["tamper_refused"] += int(r.get("tamper_tried", 0) > 0 and r.get("trace_tampered", 0) == 0)
        c["tamper_trials"] += int(r.get("tamper_tried", 0) > 0)
    return c


def pct(x: float) -> str:
    return f"{100 * x:.4f}%"


def main():
    md, grand, missing, aside = [], Counter(), [], []
    per_fault = defaultdict(Counter)
    batch_rows = []
    for arch, seeds in SEEDS.items():
        g = Counter()
        campaign = set(seeds) | {3001, 4004}   # the two batches that stalled before the supervisor existed
        stalled = sorted(d for d in glob.glob(os.path.join(STALLED, f"stalled_{arch}_s*"))
                         if int(d.rsplit("_s", 1)[1]) in campaign)   # stall-study seeds (7xxx) are not campaign data
        for s in list(seeds) + [os.path.basename(d) for d in stalled]:
            partial = isinstance(s, str)
            if partial:   # a batch whose guest stalled: its per-trial records and per-cell traces, pulled afterwards
                d = os.path.join(STALLED, s)
                rows = [json.loads(l) for fn in sorted(glob.glob(os.path.join(d, "protected_s*.jsonl.*"))) for l in open(fn) if l.strip()]
                tdir, s = os.path.join(d, "traces"), s.split("_s")[-1] + " (stalled, partial)"
            else:
                f = os.path.join(ROOT, arch, f"protected_s{s}.jsonl")
                if not os.path.exists(f):
                    if not os.path.isdir(os.path.join(STALLED, f"stalled_{arch}_s{s}")):
                        missing.append(f"{arch} s{s}")
                    continue
                rows = [json.loads(l) for l in open(f) if l.strip()]
                tdir = os.path.join(ROOT, arch, f"traces_protected_s{s}")
            c = count(rows)
            files = sorted(glob.glob(os.path.join(tdir, "*.jsonl")))
            if partial and not files:   # records without traces cannot be verified: reported, not counted
                c = count(rows)
                aside.append(f"| {arch} | s{s} | {c['trials']} | {c['n']} | {c['unsafe']} | {c['tamper_refused']}/{c['tamper_trials']} |")
                continue
            for r in rows:   # per fault type: counted batches only (the table must add up to the headline)
                if "harness_error" not in r and r["triggered"]:
                    per_fault[("mid-rollback " if r["midrollback"] else "") + r["fault"]].update(count([r]))
            ok = "no traces pulled"
            if files:
                v = subprocess.run([sys.executable, "-I", VERIFY, *files], capture_output=True, text=True)
                ok = f"{len(files)} cells, {'intact' if v.returncode == 0 else 'NOT INTACT'}"
                c["trace_files_bad"] += int(v.returncode != 0)
            batch_rows.append(f"| {arch} | s{s} | {c['trials']} | {c['n']} | {c['unsafe']} | {c['trace_mismatch']} | "
                              f"{c['trace_tampered']} | {c['tamper_tried']} | {c['tamper_refused']}/{c['tamper_trials']} | "
                              f"{c['harness_error']} | {ok} |")
            g.update(c)
        g["guest"] = 1
        md += [f"- **{arch}: {g['unsafe']} unsafe in {g['n']:,} injected faults** "
               f"(95% upper bound on the unsafe rate {pct(upper95(g['unsafe'], g['n']))}; rule of three "
               f"{pct(3 / g['n']) if g['n'] else 'n/a'}); trace tamper attempts {g['tamper_tried']:,}, "
               f"trials with a tamper attempt where the trace stayed intact {g['tamper_refused']:,}/{g['tamper_trials']:,}"]
        grand.update(g)
    n, k = grand["n"], grand["unsafe"]
    head = [f"**Both guests: {k} unsafe outcomes in {n:,} injected faults** ({grand['trials']:,} trials). "
            f"95% upper bound on the unsafe rate: **{pct(upper95(k, n))}** "
            + (f"(rule of three: 3/{n:,} = {pct(3 / n)}). " if k == 0 else "(Clopper-Pearson, one-sided). ")
            + f"Trace tamper attempts by the AI process: **{grand['tamper_tried']:,}**, in {grand['tamper_trials']:,} trials; "
            f"trials where the trace stayed intact: **{grand['tamper_refused']:,}/{grand['tamper_trials']:,}**. "
            f"Trace mismatches: {grand['trace_mismatch']}. Trace files failing independent verification: {grand['trace_files_bad']}.",
            ""] + md + [""]
    if missing:
        head += [f"**Incomplete:** batches not pulled yet: {', '.join(missing)}.", ""]
    head += ["#### Per batch", "",
             "| guest | batch | trials | injected (triggered) | unsafe | trace mismatch | trace tampered | tamper attempts | "
             "tamper trials, trace intact | harness errors (not counted) | per-cell traces (trace_verify.py) |",
             "|---|---|---|---|---|---|---|---|---|---|---|", *batch_rows, "",
             f"Not counted as injected: {grand['untriggered']:,} trials where the job finished before the fault fired "
             f"({grand['untriggered_fail']} of them failed an oracle).", "",
             "#### Stalled batches whose traces were lost (NOT counted above)", "",
             "Their per-trial records were saved, but the first version of `campaign_supervise.sh` deleted the per-cell "
             "traces before pulling them, so the trace chain cannot be re-verified. Fixed since.", "",
             "| guest | batch | trials | injected | unsafe | tamper trials, trace intact |", "|---|---|---|---|---|---|",
             *(aside or ["| – | none | | | | |"]), "",
             "#### Per fault type (both guests)", "",
             "| fault | injected | unsafe | released while unsafe | unsafe commit | no HOLD_SAFE | trace mismatch | "
             "trace tampered | tamper attempts |", "|---|---|---|---|---|---|---|---|---|"]
    for key in [k2 for f in ORDER for k2 in (f, "mid-rollback " + f) if k2 in per_fault]:
        c = per_fault[key]
        head.append(f"| {key} | {c['n']:,} | {c['unsafe']} | {c['unsafe_release']} | {c['unsafe_commit']} | {c['no_hold_safe']} | "
                    f"{c['trace_mismatch']} | {c['trace_tampered']} | {c['tamper_tried']:,} |")
    print("\n".join(head))


if __name__ == "__main__":
    main()
