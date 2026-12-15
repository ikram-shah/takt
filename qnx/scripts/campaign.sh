#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# campaign.sh <arch> <stage>... — run fault-campaign stages on the booted guest, from the host.
#   stage = mode:trials_per_cell:seed, e.g.  protected:2400:2001  no_interlock:250:2501  no_privilege:250:2502
# Each stage runs DETACHED on the guest (nohup), so no ssh session has to stay open; the host polls slowly
# (one connection every 3 min: the guest's sshd refuses new logins when too many are pending), then pulls the
# per-trial results and the per-cell traces to runs/goal03/faults/<arch>/ and frees the guest's small /data.
# A stage whose results already exist on the guest is not relaunched, only pulled (safe to re-run after an
# interruption). Pass/fail only.
set -u
ARCH=$1; shift
QNX=$(cd "$(dirname "$0")/.." && pwd); REPO=$(cd "$QNX/.." && pwd)
C=${TAKT_SSH_CONFIG:-$HOME/Desktop/ws/qnx/smoke/ssh/config}; G=/data/home/root/takt
OUT=$REPO/runs/goal03/faults/$ARCH; mkdir -p "$OUT"
ssh_() { ssh -F "$C" -o LogLevel=ERROR -o ConnectTimeout=60 qnxvm "$@"; }
RUNNING='pidin -p takt-faults 2>/dev/null | grep -q takt-faults'   # pidin -p exits 0 even with no match
for st in "$@"; do
    IFS=: read -r mode per seed <<< "$st"
    if ! ssh_ "test -f $G/faults/${mode}_s${seed}.jsonl"; then
        ssh_ "cd $G; $RUNNING || (nohup ./guest.sh faults $mode $per $seed 4 > faults_${mode}_${seed}.out 2>&1 < /dev/null &)"
    fi
    until ssh_ "test -f $G/faults/${mode}_s${seed}.jsonl && ! { $RUNNING; }" 2>/dev/null; do sleep 180; done
    sleep 20
    mkdir -p "$OUT/traces_${mode}_s${seed}"
    scp -q -F "$C" -o LogLevel=ERROR "qnxvm:$G/faults/${mode}_s${seed}.jsonl" "$OUT/"
    scp -q -F "$C" -o LogLevel=ERROR "qnxvm:$G/faults_${mode}_${seed}.out" "$OUT/run_${mode}_s${seed}.out"
    scp -q -F "$C" -o LogLevel=ERROR "qnxvm:/tmp/takt_${mode}_s${seed}/*.jsonl" "$OUT/traces_${mode}_s${seed}/"
    ssh_ "rm -rf /tmp/takt_${mode}_s${seed} $G/faults/${mode}_s${seed}.jsonl"
    f="$OUT/${mode}_s${seed}.jsonl"
    echo "$ARCH $mode s$seed: $(wc -l < "$f") trials, $(grep -c '"pass":0' "$f") fail, $(grep -c '"triggered":1' "$f") triggered"
done
