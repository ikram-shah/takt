#!/bin/bash
# run_frozen.sh <batch.json> — run a batch from a FROZEN git worktree of the current HEAD, so edits to the main tree can never
# reach a running batch. Refuses if experiments/system has uncommitted changes. Data, splits, reports stay in the main tree.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
if [ -n "$(git status --porcelain -- experiments/system ':!experiments/system/reports')" ]; then echo "refusing: experiments/system has uncommitted changes"; git status --porcelain -- experiments/system; exit 1; fi
SHA=$(git rev-parse --short=12 HEAD); WT="runs/system/wt/$SHA"
[ -d "$WT" ] || git worktree add --detach "$WT" HEAD >/dev/null
echo "frozen code: $WT ($SHA)"
exec nice -n 10 runs/venv-g4/bin/python -u "$WT/experiments/system/runner.py" "$1"
