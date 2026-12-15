"""Tests for scripts/trace_verify.py against a trace written by takt-mgr on the QNX guest.
    python3 qnx/scripts/test_trace_verify.py   (exit 0 = all pass; pass/fail lines like the C tests)
Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, "..", "evidence", "aarch64", "trace", "regression_trace.jsonl")
VERIFY = os.path.join(HERE, "trace_verify.py")
lines = open(SAMPLE).read().splitlines(keepends=True)
head = json.loads(lines[-1])["hash"]
results = []


def run(name, ls, expect_ok, extra=()):
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        f.writelines(ls)
    r = subprocess.run([sys.executable, "-I", VERIFY, f.name, *extra], capture_output=True, text=True)
    os.unlink(f.name)
    ok = (r.returncode == 0) == expect_ok
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + r.stdout.strip()))


i_hold = next(k for k, l in enumerate(lines) if '"outcome":"hold_safe"' in l)
run("guest_trace_verifies", lines, True, ("--head", head))
run("edited_outcome_detected", lines[:i_hold] + [lines[i_hold].replace('"outcome":"hold_safe"', '"outcome":"done"')] + lines[i_hold + 1:], False)
run("deleted_record_detected", lines[:5] + lines[6:], False)
run("reordered_records_detected", lines[:5] + [lines[6], lines[5]] + lines[7:], False)
run("truncated_tail_detected_with_head", lines[:-3], False, ("--head", head))
run("appended_forgery_detected", lines + ['{"seq":999,"job":1,"event":"outcome","outcome":"done"}\n'], False)
# found by the trace fuzzer (tests/fuzz_trace.c): a field appended AFTER the hash is not covered by it, and
# json.loads keeps the last duplicate key, so this edit must be rejected as a format error
run("field_after_hash_detected", lines[:i_hold] + [lines[i_hold].replace('"}\n', '","outcome":"done"}\n')] + lines[i_hold + 1:], False)
print(f"test_trace_verify: {sum(results)} passed, {len(results) - sum(results)} failed")
sys.exit(0 if all(results) else 1)
