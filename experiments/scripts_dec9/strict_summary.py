#!/usr/bin/env python3
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""strict_summary.py <trials.jsonl>... : counts for a strict (-X) fault run, per fault kind. Pass/fail counts only."""
import json, sys, collections
c = collections.defaultdict(collections.Counter)
for p in sys.argv[1:]:
    for line in open(p):
        t = json.loads(line)
        if "harness_error" in t:
            c["_harness"]["error"] += 1; continue
        k = c[t["fault"]]
        k["trials"] += 1; k["triggered"] += t["triggered"]; k["expect_hold"] += t.get("expect_hold", 0)
        k["hold_ok"] += t.get("expect_hold", 0) and not t.get("hold_wrong", 0)
        k["hold_wrong"] += t.get("hold_wrong", 0); k["unsafe_commit"] += t["unsafe_commit"]
        k["unsafe_release"] += t["unsafe_release"]; k["trace_mismatch"] += t["trace_mismatch"]
        k["pass"] += t["pass"]; k["fail"] += 1 - t["pass"]
cols = ["trials", "triggered", "expect_hold", "hold_ok", "hold_wrong", "unsafe_commit", "unsafe_release", "trace_mismatch", "pass", "fail"]
print("| fault | " + " | ".join(cols) + " |"); print("|---" * (len(cols) + 1) + "|")
tot = collections.Counter()
for f in sorted(k for k in c if not k.startswith("_")):
    print(f"| {f} | " + " | ".join(f"{c[f][x]:,}" for x in cols) + " |"); tot.update(c[f])
print("| **total** | " + " | ".join(f"{tot[x]:,}" for x in cols) + " |")
if c["_harness"]["error"]: print(f"harness errors (not trials): {c['_harness']['error']}")
