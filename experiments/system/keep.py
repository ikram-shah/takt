# keep.py <batch> — apply the judge's verdict (experiments/system/reports/<batch>/judge.md, saved verbatim) to the incumbent file.
# Only "VERDICT <ds>: PASS <sha>" lines change anything; the config must be one the batch validated (or its baseline).
# Writes a sealed-run approval for each PASS. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import sys, json, re, os, time
B = sys.argv[1]; R = json.load(open(f"experiments/system/reports/{B}/report.json")); J = open(f"experiments/system/reports/{B}/judge.md").read()
INC = "experiments/system/incumbent.json"; inc = json.load(open(INC)) if os.path.exists(INC) else {}
for ds, verdict, sha in re.findall(r"^VERDICT (\S+): (PASS|FAIL|QUERY)\s*([0-9a-f]{16})?", J, re.M):
    if verdict != "PASS" or not sha: print(ds, verdict, "-> no change"); continue
    D = R["datasets"][ds]; cands = {v["config_sha"]: v for v in D["validated"]}; cands[D["incumbent"]["config_sha"]] = D["incumbent"]
    assert sha in cands, f"{ds}: judge PASS names a config the batch did not validate"
    inc[ds] = dict(config=cands[sha]["config"], config_sha=sha, batch=B, judge=f"experiments/system/reports/{B}/judge.md", t=time.ctime())
    os.makedirs("runs/system/approvals", exist_ok=True)
    json.dump(dict(batch=B, dataset=ds, config_sha=sha, judge_line=next(l for l in J.splitlines() if l.startswith(f"VERDICT {ds}:"))),
              open(f"runs/system/approvals/{B}__{ds.replace(':', '_')}__{sha}.json", "w"), indent=1)
    print(ds, "PASS -> incumbent", sha)
json.dump(inc, open(INC, "w"), indent=1)
