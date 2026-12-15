#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# v5_all.sh — policy v5 on both secure images, then the plain suite on both original guests. Detached.
# Logs: runs/secpol_v5/run.log, runs/dec8_v5_plain/run.log (each ends with ALL DONE).
R=$HOME/Desktop/ws/qnx/takt; S=$HOME/Desktop/ws/qnx/smoke; O=$R/runs/dec8_v5_plain; mkdir -p $O; L=$O/run.log
caffeinate -dimsu -w $$ &
cd $R && bash experiments/scripts_dec8/secpol_v5.sh
log() { echo "$(date -u +%FT%TZ) $*" >> $L; }
(cd $S && nice -n 10 ./run-vm.sh aarch64le > /dev/null 2>&1)
TAKT_SSH_CONFIG=$S/ssh/config nice -n 10 qnx/scripts/run_on_vm.sh aarch64le > $O/plain-aarch64.txt 2>&1
log "plain aarch64: $(grep -c '^PASS' $O/plain-aarch64.txt) PASS, $(grep -c '^FAIL' $O/plain-aarch64.txt) FAIL; $(grep 'exit codes' $O/plain-aarch64.txt)"
ssh -F $S/ssh/config -o LogLevel=ERROR qnxvm sync; kill $(cat $S/vm/output/qemu.pid) 2>/dev/null
(cd $S && TAKT_SSH_PORT=2223 TAKT_BRIDGE_PORT=7071 TAKT_SSH_CONFIG=$S/ssh/config-x86 nice -n 10 ./run-vm.sh x86_64 > /dev/null 2>&1)
TAKT_SSH_CONFIG=$S/ssh/config-x86 TAKT_BRIDGE_PORT=7071 nice -n 10 qnx/scripts/run_on_vm.sh x86_64 > $O/plain-x86.txt 2>&1
log "plain x86: $(grep -c '^PASS' $O/plain-x86.txt) PASS, $(grep -c '^FAIL' $O/plain-x86.txt) FAIL; $(grep 'exit codes' $O/plain-x86.txt)"
ssh -F $S/ssh/config-x86 -o LogLevel=ERROR qnxvm sync; kill $(cat $S/vm-x86/output/qemu.pid) 2>/dev/null
log "ALL DONE"
