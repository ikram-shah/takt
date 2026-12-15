#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# faults_strict.sh <tag> <kinds> <per_cell> <seed> [extra takt-faults flags]
# Strict fault run on both plain guests in parallel (4 cells each, takt-mgr -I). Waits for nothing: run after the suite
# (run_on_vm.sh has copied the current build). Results: runs/dec9/<tag>_<arch>.jsonl + summary in runs/dec9/<tag>.md
R=$HOME/Desktop/ws/qnx/takt; S=$HOME/Desktop/ws/qnx/smoke; T=${1:?tag}; K=${2:?kinds}; N=${3:?per_cell}; SEED=${4:?seed}; X=${5:-}
G=/data/home/root/takt; cd $R; mkdir -p runs/dec9
caffeinate -dimsu -w $$ &
one() { # arch cfg seed
  ssh -F $2 -o LogLevel=ERROR -o ServerAliveInterval=30 qnxvm "cd $G && TAKT_FAULT_FLAGS='-F $K -X $X' ./guest.sh faults protected $N $3 4" > runs/dec9/${T}_$1.log 2>&1
  scp -q -F $2 -o LogLevel=ERROR qnxvm:$G/faults/protected_s$3.jsonl runs/dec9/${T}_$1.jsonl
}
ARCHES=${ARCHES:-"x86_64 aarch64le"}   # e.g. ARCHES=aarch64le to rerun one guest
for a in $ARCHES; do
  [ $a = x86_64 ] && one x86_64 $S/ssh/config-x86 $SEED &
  [ $a = aarch64le ] && one aarch64le $S/ssh/config $((SEED + 1)) &
done
wait
{ echo "# $T ($K), $N trials x 4 cells per guest, $(date -u +%FT%TZ)"; for a in $ARCHES; do
  echo; echo "## $a"; grep -E "takt-faults|records=|trials:" runs/dec9/${T}_$a.log; echo
  python3 experiments/scripts_dec9/strict_summary.py runs/dec9/${T}_$a.jsonl; done; } > runs/dec9/$T.md
echo "$(date -u +%FT%TZ) $T DONE" >> runs/dec9/suites.log
