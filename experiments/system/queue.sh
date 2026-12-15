#!/bin/bash
# queue.sh <batch> [<batch> ...] — run batches one after another from frozen worktrees, after any running runner.py exits.
# Skips a batch whose report already exists. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
cd "$(git rev-parse --show-toplevel)"
while pgrep -f "experiments/system/runner.py" >/dev/null; do sleep 60; done
for b in "$@"; do
  [ -f "experiments/system/reports/$b/report.json" ] && continue
  until experiments/system/run_frozen.sh "experiments/system/batches/$b.json" > "runs/system/$b.log" 2>&1; do
    grep -q "refusing: experiments/system has uncommitted" "runs/system/$b.log" || break; sleep 300; done   # wait for a clean tree
done
