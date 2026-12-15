# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""Run a command, sample summed RSS of its whole process tree every 0.25 s, report wall time + peak.

Usage: python scripts/measure.py OUT.json -- cmd args...
"""
import json, subprocess, sys, time
import psutil

out = sys.argv[1]
cmd = sys.argv[sys.argv.index("--") + 1:]
t0 = time.time()
p = subprocess.Popen(cmd)
proc = psutil.Process(p.pid)
peak = 0
peak_n = 0
while p.poll() is None:
    try:
        procs = [proc] + proc.children(recursive=True)
        rss = 0
        for q in procs:
            try:
                rss += q.memory_info().rss
            except psutil.Error:
                pass
        if rss > peak:
            peak, peak_n = rss, len(procs)
    except psutil.Error:
        pass
    time.sleep(0.25)
wall = time.time() - t0
res = {"cmd": cmd, "returncode": p.returncode, "wall_s": wall,
       "peak_tree_rss_mb": peak / 2**20, "procs_at_peak": peak_n}
json.dump(res, open(out, "w"), indent=2)
print("MEASURE", json.dumps(res))
sys.exit(p.returncode)
