#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# takt_dies.sh <tag> <batches> <per_cell> <seed> — "what if Takt dies while the robot moves?", both plain guests.
# Each batch: guest.sh faults protected <per_cell> <seed+k> 4  (4 cells, takt-mgr -I, QNX slm restarts takt-mgr on any
# abnormal exit) with only the supervisor faults: takt-mgr SIGKILL (mgr_kill), SIGSTOP (mgr_stop), link to plc-sim
# cut (plc_link). Same oracle as the campaign: a trial passes only if plc-sim saw nothing unsafe and the record matches.
# A batch whose guest stops answering ssh for 6 minutes is STALLED: its partial records are kept apart, the guest is
# rebooted and the next batch runs. Pass/fail and counts only: no timing.
# Results: runs/dec10/<tag>/<arch>_s<seed>.{jsonl,log}, summary: experiments/scripts_dec10/takt_dies_summary.py
R=$HOME/Desktop/ws/qnx/takt; S=$HOME/Desktop/ws/qnx/smoke; T=${1:?tag}; B=${2:?batches}; N=${3:?per_cell}; SEED=${4:?seed}
G=/data/home/root/takt; OUT=$R/runs/dec10/$T; mkdir -p "$OUT"; cd "$R"
caffeinate -dimsu -w $$ &
one() {   # arch cfg first_seed
    local a=$1 cfg=$2 s0=$3 sdp
    sdp=$([ $a = x86_64 ] && echo x86_64 || echo aarch64le)
    q() { ssh -F "$cfg" -o LogLevel=ERROR -o ConnectTimeout=60 -o ServerAliveInterval=30 qnxvm "$@"; }
    # QNX's own launcher from the SDP (the guests do not have it); run_on_vm.sh has copied the current build
    docker exec qnx-build bash -lc "cat ~/qnx800/target/qnx/$sdp/usr/sbin/slm" > "$OUT/slm_$a"
    scp -q -F "$cfg" -o LogLevel=ERROR "$OUT/slm_$a" qnxvm:$G/slm && q "chmod 755 $G/slm"
    scp -q -F "$cfg" -o LogLevel=ERROR "$R/qnx/build/$sdp/takt-faults" qnxvm:$G/takt-faults && q "chmod 755 $G/takt-faults"
    for ((k = 0; k < B; k++)); do
        local s=$((s0 + k))
        echo "$(date -u +%FT%TZ) $a s$s start" >> "$OUT/driver.log"
        q "cd $G && TAKT_RESTARTER=slm TAKT_FAULT_FLAGS='-F mgr_kill,mgr_stop,plc_link' ./guest.sh faults protected $N $s 4" \
            > "$OUT/${a}_s$s.log" 2>&1 &
        local cp=$! miss=0
        while kill -0 $cp 2>/dev/null; do
            sleep 120
            if q true 2>/dev/null; then miss=0; else miss=$((miss + 1)); fi
            if [ $miss -ge 3 ]; then
                echo "$(date -u +%FT%TZ) $a s$s STALLED (ssh silent): rebooting the guest" >> "$OUT/driver.log"
                kill $cp 2>/dev/null
                local vm=$S/$([ $a = x86_64 ] && echo vm-x86 || echo vm)
                kill "$(cat $vm/output/qemu.pid)" 2>/dev/null; sleep 5
                if [ $a = x86_64 ]; then (cd $S && TAKT_SSH_CONFIG=$cfg TAKT_SSH_PORT=2223 TAKT_BRIDGE_PORT=7071 ./run-vm.sh x86_64 >/dev/null 2>&1)
                else (cd $S && ./run-vm.sh aarch64le >/dev/null 2>&1); fi
                mkdir -p "$OUT/stalled_${a}_s$s"
                scp -q -F "$cfg" -o LogLevel=ERROR "qnxvm:$G/faults/protected_s$s.jsonl.*" "$OUT/stalled_${a}_s$s/" 2>/dev/null
                q "slay -f takt-mgr plc-sim takt-bridge takt-faults slm 2>/dev/null; rm -f $G/faults/protected_s$s.jsonl*" 2>/dev/null
                break
            fi
        done
        wait $cp 2>/dev/null
        scp -q -F "$cfg" -o LogLevel=ERROR qnxvm:$G/faults/protected_s$s.jsonl "$OUT/${a}_s$s.jsonl" 2>/dev/null
        echo "$(date -u +%FT%TZ) $a s$s end: $(grep -E '^trials:' "$OUT/${a}_s$s.log")" >> "$OUT/driver.log"
    done
}
ARCHES=${ARCHES:-"x86_64 aarch64le"}
jobs_=""
for a in $ARCHES; do
    [ $a = x86_64 ] && { one x86_64 $S/ssh/config-x86 $SEED & jobs_="$jobs_ $!"; }
    [ $a = aarch64le ] && { one aarch64le $S/ssh/config $((SEED + 1000)) & jobs_="$jobs_ $!"; }
done
for j in $jobs_; do wait $j; done   # not a bare wait: caffeinate -w $$ would never end
echo "$(date -u +%FT%TZ) DONE" >> "$OUT/driver.log"
