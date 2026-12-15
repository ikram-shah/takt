#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# campaign12.sh <tag> <batches> <per_cell> <seed> — the fault campaign re-run on the 12 Dec decision rule (core 72a2362,
# with the 8a RESULT-sender check), both plain guests: same harness, default fault mix, protected mode and oracle as
# the earlier fault campaign. Counts only; no timing.
# MIX=both: every other batch runs the supervisor faults instead (takt-mgr SIGKILL / SIGSTOP / link cut, slm restarts
# takt-mgr), into <out>/dies/. A file <out>/STOP ends the run after the batches in flight.
# Results: runs/dec12/<tag>/<arch>_s<seed>.{jsonl,log}, summary: experiments/scripts_dec12/campaign12_summary.py
R=$HOME/Desktop/ws/qnx/takt; S=$HOME/Desktop/ws/qnx/smoke; T=${1:?tag}; B=${2:?batches}; N=${3:?per_cell}; SEED=${4:?seed}
G=/data/home/root/takt; OUT=$R/runs/dec12/$T; mkdir -p "$OUT"; cd "$R"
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
        [ -f "$OUT/STOP" ] && { echo "$(date -u +%FT%TZ) $a STOP file: no more batches" >> "$OUT/driver.log"; break; }
        local s=$((s0 + k)) D=$OUT ENVS=""
        if [ "${MIX:-}" = both ] && [ $((k % 2)) = 1 ]; then   # every other batch: the supervisor faults (Takt dies)
            D=$OUT/dies; ENVS="TAKT_RESTARTER=slm TAKT_FAULT_FLAGS='-F mgr_kill,mgr_stop,plc_link'"
        fi
        mkdir -p "$D"
        echo "$(date -u +%FT%TZ) $a s$s start$([ "$D" != "$OUT" ] && echo ' (dies)')" >> "$OUT/driver.log"
        q "cd $G && $ENVS ./guest.sh faults protected $N $s 4" \
            > "$D/${a}_s$s.log" 2>&1 &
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
                mkdir -p "$D/stalled_${a}_s$s"
                scp -q -F "$cfg" -o LogLevel=ERROR "qnxvm:$G/faults/protected_s$s.jsonl.*" "$D/stalled_${a}_s$s/" 2>/dev/null
                q "slay -f takt-mgr plc-sim takt-bridge takt-faults slm 2>/dev/null; rm -f $G/faults/protected_s$s.jsonl*" 2>/dev/null
                break
            fi
        done
        wait $cp 2>/dev/null
        scp -q -F "$cfg" -o LogLevel=ERROR qnxvm:$G/faults/protected_s$s.jsonl "$D/${a}_s$s.jsonl" 2>/dev/null
        # disk hygiene (the guests' /data is 63 MB; a full disk broke batches on 12 Dec): keep the batch's per-cell
        # records on the host, then free them on the guest
        mkdir -p "$D/traces/${a}_s$s" && scp -q -r -F "$cfg" -o LogLevel=ERROR "qnxvm:/tmp/takt_protected_s$s/*" "$D/traces/${a}_s$s/" 2>/dev/null
        q "rm -rf /tmp/takt_protected_s$s $G/faults/protected_s$s.jsonl*; sync" 2>/dev/null
        echo "$(date -u +%FT%TZ) $a s$s guest /data: $(q 'df -h /data | tail -1' 2>/dev/null)" >> "$OUT/driver.log"
        echo "$(date -u +%FT%TZ) $a s$s end: $(grep -E '^trials:' "$D/${a}_s$s.log")" >> "$OUT/driver.log"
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
