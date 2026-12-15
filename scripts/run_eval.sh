#!/bin/zsh
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# Step 2: lerobot-eval baseline, 50 episodes per task, measured.
set -e
cd "$(dirname $0)/.."
export MUJOCO_GL=glfw
DEV=${DEV:-mps}
for pair in insertion:AlohaInsertion-v0 transfer_cube:AlohaTransferCube-v0; do
  name=${pair%%:*}; task=${pair##*:}
  out=runs/eval_$name
  rm -rf $out
  .venv/bin/python scripts/measure.py runs/measure_eval_$name.json -- \
    .venv/bin/lerobot-eval --policy.path=lerobot/act_aloha_sim_${name}_human --env.type=aloha \
      --env.task=$task --eval.n_episodes=50 --eval.batch_size=1 --policy.device=$DEV \
      --output_dir=$out > runs/eval_$name.log 2>&1
done
