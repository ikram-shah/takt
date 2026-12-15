# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""Segment step budgets = longest successful segment duration seen in the 20-episode GT runs + 50 steps (1 s)."""
import json
SLACK = 50
out, detail = {}, {}
for task, segs in {"insertion": ["grasp", "lift", "insert"], "transfer_cube": ["grasp", "lift", "handover"]}.items():
    rows = json.load(open(f"runs/gt_{task}/summary.json"))["rows"]
    b, d = {}, {}
    for i, seg in enumerate(segs):
        durs = []
        for r in rows:
            end = r[f"first_{seg}_step"]
            if seg == "insert" and end is None:
                end = r["env_success_step"]  # more samples for the rare final segment
            start = 0 if i == 0 else r[f"first_{segs[i-1]}_step"]
            if end is not None and start is not None and end > start:
                durs.append(end - start)
        b[seg] = max(durs) + SLACK
        d[seg] = {"n": len(durs), "min": min(durs), "max": max(durs)}
    out[task], detail[task] = b, d
json.dump(out, open("runs/budgets.json", "w"), indent=2)
json.dump(detail, open("runs/budgets_detail.json", "w"), indent=2)
print(json.dumps(out), json.dumps(detail))
