#!/bin/bash
# campaign_supervise.sh <arch> <first_seed> <n_batches> <trials_per_cell> — host side: run fault-campaign batches one
# at a time through campaign.sh, and recover from a stalled guest. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
#
# A batch is declared STALLED when the guest's sshd has not answered for 30 minutes (checked every 10 minutes).
# Then: the per-trial records already written on the guest are copied to runs/fault100k/stalled_<arch>_s<seed>/
# with the per-cell traces from the guest's /tmp (on disk, so they survive), the guest is restarted, and the next seed runs. After every batch the guest's /data usage is logged (stall diagnosis).
# env: TAKT_SSH_CONFIG, TAKT_VM_DIR / TAKT_SSH_PORT / TAKT_BRIDGE_PORT (for the restart), TAKT_QEMU_MON (monitor
# socket: on a stall, the frozen guest's QEMU state is saved before the restart), TAKT_QEMU_SER (serial console
# socket: on a stall, pidin from the guest's console shell is saved too). Pass/fail only, no timing.
set -u
ARCH=$1; SEED=$2; N=$3; PER=$4
QNX=$(cd "$(dirname "$0")/.." && pwd); REPO=$(cd "$QNX/.." && pwd)
C=${TAKT_SSH_CONFIG:?}; SMOKE=$HOME/Desktop/ws/qnx/smoke; G=/data/home/root/takt
LOG=$REPO/runs/fault100k/supervise_$ARCH.log
ssh_() { ssh -F "$C" -o LogLevel=ERROR -o ConnectTimeout=120 qnxvm "$@"; }
restart() {
    local pidf=${TAKT_VM_DIR:-$SMOKE/$([ "$ARCH" = x86_64 ] && echo vm-x86 || echo vm)}/output/qemu.pid
    kill "$(cat "$pidf")" 2>/dev/null; sleep 5
    (cd "$SMOKE" && nice -n 10 ./run-vm.sh "$ARCH" >/dev/null 2>&1)
}
for ((k = 0; k < N; k++)); do
    s=$((SEED + k))
    echo "$(date -u +%FT%TZ) $ARCH s$s start" >> "$LOG"
    TAKT_SSH_CONFIG=$C nice -n 10 "$QNX/scripts/campaign.sh" "$ARCH" "protected:$PER:$s" >> "$REPO/runs/fault100k/$ARCH.log" 2>&1 &
    cp=$!
    miss=0
    while kill -0 $cp 2>/dev/null; do
        sleep 600
        if ssh_ true 2>/dev/null; then miss=0; else miss=$((miss + 1)); fi
        if [ $miss -ge 3 ]; then
            echo "$(date -u +%FT%TZ) $ARCH s$s STALLED (sshd silent 30 min): restarting guest" >> "$LOG"
            if [ -n "${TAKT_QEMU_MON:-}" ] && [ -S "$TAKT_QEMU_MON" ]; then   # snapshot the frozen guest first
                d0=$REPO/runs/fault100k/stalled_${ARCH}_s$s; mkdir -p "$d0"
                for cmd in "info status" "info cpus" "info registers -a" "info usernet" "info irq" "info network"; do
                    echo "== $cmd"; printf '%s\n' "$cmd" | nc -U -w 3 "$TAKT_QEMU_MON" 2>&1 | tr -d '\r'
                done > "$d0/qemu_monitor_snapshot.txt"
                ps -o pcpu=,rss=,command= -p "$(cat "${TAKT_VM_DIR:-$SMOKE/$([ "$ARCH" = x86_64 ] && echo vm-x86 || echo vm)}/output/qemu.pid")" >> "$d0/qemu_monitor_snapshot.txt" 2>&1
                vmd=${TAKT_VM_DIR:-$SMOKE/$([ "$ARCH" = x86_64 ] && echo vm-x86 || echo vm)}
                if [ -n "${TAKT_QEMU_SER:-}" ] && [ -S "$TAKT_QEMU_SER" ]; then   # ask the guest's console shell
                    n0=$(wc -c < "$vmd/output/qemu.out")
                    { sleep 1; printf '\n'; sleep 2
                      printf 'echo SNAP-BEGIN; pidin -F "%%a %%b %%N %%p %%J %%B" ; echo SNAP-END\n'; sleep 25; } | nc -U "$TAKT_QEMU_SER" > /dev/null 2>&1
                    tail -c +$((n0 + 1)) "$vmd/output/qemu.out" | tr -d '\r' > "$d0/console_pidin.txt"
                    echo "$(date -u +%FT%TZ) $ARCH s$s console snapshot: $(grep -c . "$d0/console_pidin.txt") lines" >> "$LOG"
                fi
                tail -50 "$vmd/output/qemu.out" > "$d0/serial_tail.txt" 2>&1
                echo "$(date -u +%FT%TZ) $ARCH s$s snapshot saved: $d0/qemu_monitor_snapshot.txt" >> "$LOG"
            fi
            pkill -P $cp 2>/dev/null; kill $cp 2>/dev/null
            restart
            d=$REPO/runs/fault100k/stalled_${ARCH}_s$s; mkdir -p "$d"
            scp -q -F "$C" -o LogLevel=ERROR "qnxvm:$G/faults/protected_s$s.jsonl.*" "$d/" 2>/dev/null
            # the per-cell traces too (/tmp is /data/var/tmp: it survives the restart); without them the partial
            # batch cannot be verified and is reported outside the headline
            mkdir -p "$d/traces" && scp -q -F "$C" -o LogLevel=ERROR "qnxvm:/tmp/takt_protected_s$s/*.jsonl" "$d/traces/" 2>/dev/null
            ssh_ "rm -f $G/faults/protected_s$s.jsonl*; rm -rf /tmp/takt_protected_s$s" 2>/dev/null
            echo "$(date -u +%FT%TZ) $ARCH s$s partial records saved: $(cat "$d"/* 2>/dev/null | wc -l) lines" >> "$LOG"
            break
        fi
    done
    wait $cp 2>/dev/null
    echo "$(date -u +%FT%TZ) $ARCH s$s end; guest /data: $(ssh_ 'df -h /data | tail -1' 2>/dev/null)" >> "$LOG"
done
echo "$(date -u +%FT%TZ) $ARCH supervisor done" >> "$LOG"
