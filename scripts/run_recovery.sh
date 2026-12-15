#!/bin/zsh
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# Step 4: recovery experiment (measured).
cd "$(dirname $0)/.."
export MUJOCO_GL=glfw
.venv/bin/python scripts/measure.py runs/measure_rec_insertion.json -- .venv/bin/python -m takt.sim.recovery --task insertion --episodes 130 --seed0 5000 --budgets runs/budgets.json --out runs/rec_insertion > runs/rec_insertion.log 2>&1
.venv/bin/python scripts/measure.py runs/measure_rec_transfer_cube.json -- .venv/bin/python -m takt.sim.recovery --task transfer_cube --episodes 150 --seed0 5000 --budgets runs/budgets.json --out runs/rec_transfer_cube > runs/rec_transfer_cube.log 2>&1
# Variant (added after the first results): adaptive rollback to the segment whose precondition was lost. Same seeds.
for t in insertion transfer_cube; do
  n=130; [ $t = transfer_cube ] && n=150
  .venv/bin/python scripts/measure.py runs/measure_rec_${t}_adaptive.json -- .venv/bin/python -m takt.sim.recovery --task $t --episodes $n --seed0 5000 --budgets runs/budgets.json --adaptive --out runs/rec_${t}_adaptive > runs/rec_${t}_adaptive.log 2>&1
done
