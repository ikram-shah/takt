#!/usr/bin/env python3
"""export_run.py <takt trace .jsonl> <out .json> <source text>

Turns a Takt record (the hash-chained .jsonl takt-mgr writes on QNX) into the judge app's replay format:
  {source, link, genesis, entries: [{seq, t_ms, event, decision, reason, record_hex, hash}]}
- record_hex is the exact bytes Takt hashed: the line up to (not including) ,"hash":
- link is "core": Takt's chain is not SHA-256(prev || record); each record names the previous link in its
  "prev" field and its hash is SHA-256 of the record. The app verifies with the wasm core's takt_wasm_chain_link
  (qnx/src/takt_chain.c, the same function takt-mgr's verifier uses).
- t_ms is null: Takt's record has no timestamps, and no QNX timing is published.
The chain is verified here first (same rule); a broken chain is not exported.
Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""
import hashlib
import json
import sys

ZERO = "0" * 64
DECISION = {"run": "ACK", "commit": "COMMIT", "done": "COMMIT", "rollback": "RECOVER", "hold_safe": "HOLD",
            "release": "RELEASED", "refused": "REFUSED"}   # refused: a RESULT from a sender without takt:result (8a)


def main():
    src, out, source = sys.argv[1], sys.argv[2], sys.argv[3]
    lines = [l for l in open(src, encoding="utf-8").read().splitlines() if l.strip()]
    prev = ZERO
    genesis = None
    entries = []
    for i, line in enumerate(lines):
        cut = line.index(',"hash":"')
        rec = line[:cut].encode()
        h = line[cut + 9:cut + 9 + 64]
        if line[cut + 9 + 64:] != '"}':
            sys.exit(f"line {i + 1}: text after the hash")
        r = json.loads(line)
        if genesis is None:
            genesis = r["prev"]   # a file may start mid-chain (a trace that kept growing): its first prev
            prev = genesis
        tag = f'"prev":"{prev}"'.encode()
        if not rec.endswith(tag) or hashlib.sha256(rec).hexdigest() != h:
            sys.exit(f"line {i + 1}: chain broken; not exported")
        prev = h
        ev = r["event"]
        what = f"job {r['job']} seg {r['seg']}: {ev}"
        if r["verdict"]:
            what += f" ({r['verdict']})"
        if ev == "outcome":
            what = f"job {r['job']}: outcome {r['outcome']}"
        entries.append({"seq": r["seq"], "t_ms": None, "event": what,
                        "decision": DECISION.get(r["action"]) if ev != "outcome" else None,
                        "reason": r["reason"], "record_hex": rec.hex(), "hash": h})
    json.dump({"source": source, "link": "core", "genesis": genesis or ZERO, "entries": entries},
              open(out, "w", encoding="utf-8"), indent=1)
    print(f"{out}: {len(entries)} entries, chain verified, final link {prev[:16]}...")


if __name__ == "__main__":
    main()
