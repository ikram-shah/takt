"""Verify takt trace files and turn them into an eval set (fleet side; standard library only).

    python3 trace_verify.py cell0.jsonl [cell1.jsonl ...] [--head HEX] [--jobs out.jsonl]

For every file: recompute each record's SHA-256 over the text before ,"hash": and check the "prev" chain from
64 zeros (an independent implementation of qnx/src/takt_trace.c). Optionally compare the final hash with the
head takt-mgr published (`cat /dev/takt` -> head=...) to detect a truncated tail.
--jobs writes one eval row per job: cell, job, outcome, reason, steps, commits, rollbacks, verdict counts.
Exit status 0 only if every file verifies.
Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, OrderedDict

ZERO = "0" * 64


def verify(path: str):
    prev, n, jobs = ZERO, 0, OrderedDict()
    with open(path, "rb") as f:
        for raw in f:
            line = raw.decode()
            cut = line.find(',"hash":"')
            if cut < 0 or not line.endswith("}\n"):
                return False, n, f"record {n}: bad format", prev, jobs
            rec = json.loads(line)
            # the hash must be the last field with nothing after it: json.loads keeps the LAST duplicate key, so an
            # appended ',"outcome":"done"' after the hash would otherwise change what we read without breaking the hash
            if line[cut:] != ',"hash":"' + str(rec.get("hash", "")) + '"}\n' or len(rec.get("hash", "")) != 64:
                return False, n, f"record {n}: bad format (text after the hash)", prev, jobs
            if rec["prev"] != prev:
                return False, n, f"record {n}: prev mismatch (record missing or reordered)", prev, jobs
            h = hashlib.sha256(line[:cut].encode()).hexdigest()
            if h != rec["hash"]:
                return False, n, f"record {n}: hash mismatch (record edited)", prev, jobs
            prev = h
            n += 1
            if rec["event"] == "config":   # operator changed the checker/thresholds: chained, but part of no job
                continue
            key = (rec["cell"], rec["job"])
            if rec["event"] == "begin" and rec["step"] == 0:
                jobs[key] = {"cell": rec["cell"], "job": rec["job"], "outcome": None, "reason": None, "steps": 0,
                             "commits": 0, "rollbacks": 0, "verdicts": Counter()}
            j = jobs.setdefault(key, {"cell": rec["cell"], "job": rec["job"], "outcome": None, "reason": None, "steps": 0,
                                      "commits": 0, "rollbacks": 0, "verdicts": Counter()})
            j["steps"] += 1
            j["commits"] += rec["action"] in ("commit", "done")
            j["rollbacks"] += rec["action"] == "rollback"
            if rec["verdict"]:
                j["verdicts"][rec["verdict"]] += 1
            if rec["event"] == "outcome":
                j["outcome"], j["reason"] = rec["outcome"], rec["reason"]
    return True, n, "ok", prev, jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--head", help="head hash published by takt-mgr (single file only)")
    ap.add_argument("--jobs", help="write one eval row per job (JSON lines)")
    a = ap.parse_args()
    ok_all, rows = True, []
    for p in a.files:
        ok, n, msg, last, jobs = verify(p)
        head = ""
        if ok and a.head:
            ok = last == a.head
            head = " head=matches" if ok else " head=DIFFERS (tail missing or extra)"
        outcomes = Counter(j["outcome"] for j in jobs.values())
        print(f"{p}: records={n} chain={'ok' if ok else 'BROKEN'}{head} {'' if msg == 'ok' else msg} "
              f"jobs={len(jobs)} outcomes={dict(outcomes)}")
        ok_all &= ok
        rows += [dict(j, verdicts=dict(j["verdicts"])) for j in jobs.values()]
    if a.jobs:
        with open(a.jobs, "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
