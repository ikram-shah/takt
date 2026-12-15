#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# stall_study.sh — run campaign batches on both original plain guests with a QEMU monitor socket, so that the next
# guest freeze is captured (QEMU status, CPUs, registers, user-mode network connections, and pidin typed into the
# guest's serial console shell) before the supervisor
# restarts it. Results are a stall study, NOT part of the 100k totals (seeds 7001+ x86_64, 7101+ aarch64le).
# Detached: nohup experiments/scripts_dec8/stall_study.sh &   Log: runs/stall_study/run.log (ends with ALL DONE)
set -u
R=$HOME/Desktop/ws/qnx/takt; S=$HOME/Desktop/ws/qnx/smoke; O=$R/runs/stall_study; mkdir -p $O; L=$O/run.log
log() { echo "$(date -u +%FT%TZ) $*" >> $L; }
cd $R; caffeinate -dimsu -w $$ &
log start
export TAKT_SOURCE_NOTE=stall_study
# x86_64 guest 1 (vm-x86, port 2223) and aarch64le guest 1 (vm, port 2222), each with its own monitor socket
MX=$S/vm-x86/mon.sock; MA=$S/vm/mon.sock; SX=$S/vm-x86/ser.sock; SA=$S/vm/ser.sock
(cd $S && TAKT_QEMU_MON=$MX TAKT_QEMU_SER=$SX TAKT_SSH_PORT=2223 TAKT_BRIDGE_PORT=7071 TAKT_SSH_CONFIG=$S/ssh/config-x86 nice -n 15 ./run-vm.sh x86_64 > /dev/null 2>&1)
(cd $S && TAKT_QEMU_MON=$MA TAKT_QEMU_SER=$SA nice -n 15 ./run-vm.sh aarch64le > /dev/null 2>&1)
for m in $MX $MA; do log "monitor $m: $(printf 'info status\n' | nc -U -w 3 $m 2>&1 | tr -d '\r' | grep -i 'VM status' | head -1)"; done
TAKT_QEMU_MON=$MX TAKT_QEMU_SER=$SX TAKT_SSH_CONFIG=$S/ssh/config-x86 TAKT_SSH_PORT=2223 TAKT_BRIDGE_PORT=7071 \
  qnx/scripts/campaign_supervise.sh x86_64 ${X0:-7003} 6 2400 &
p1=$!
TAKT_QEMU_MON=$MA TAKT_QEMU_SER=$SA TAKT_SSH_CONFIG=$S/ssh/config qnx/scripts/campaign_supervise.sh aarch64le ${A0:-7104} 8 600 &
p2=$!
wait $p1 $p2
log "batches done; stalls: $(grep -h 'T.*s7[01][0-9][0-9] STALLED' runs/fault100k/supervise_*.log | wc -l | tr -d ' ')"
ls -d runs/fault100k/stalled_*_s7* 2>/dev/null >> $L
for pf in $S/vm-x86/output/qemu.pid $S/vm/output/qemu.pid; do kill $(cat $pf) 2>/dev/null; done
log "ALL DONE"
