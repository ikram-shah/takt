#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# frozen_disk.sh — on the two spare plain images (x86_64 vm-x86b port 2250, aarch64le codelab-run/vm port 2240):
# full suite with the current build (trace writer thread), then `guest.sh frozen_disk` with the new takt-mgr and,
# as negative control, with the campaign's old synchronous-trace takt-mgr (runs/build_campaign100k/<arch>/).
# Detached: nohup experiments/scripts_dec8/frozen_disk.sh &   Log: runs/frozen_disk/run.log (ends with ALL DONE)
set -u
R=$HOME/Desktop/ws/qnx/takt; S=$HOME/Desktop/ws/qnx/smoke; G=/data/home/root/takt; O=$R/runs/frozen_disk
mkdir -p $O; L=$O/run.log
log() { echo "$(date -u +%FT%TZ) $*" >> $L; }
cd $R; caffeinate -dimsu -w $$ &
log start
for spec in "x86_64:$S/vm-x86b:2250:7090:$S/ssh/config-x86b" "aarch64le:$HOME/Desktop/ws/qnx/codelab-run/vm:2240:7080:$S/ssh/config-a2"; do
  IFS=: read ARCH VM PORT BR CFG <<< "$spec"
  for p in $(pgrep -f qemu-system); do ps -o command= -p $p | grep -q "hostfwd=tcp:127.0.0.1:$PORT-" && kill $p; done; sleep 2
  (cd $S && TAKT_VM_DIR=$VM TAKT_SSH_PORT=$PORT TAKT_BRIDGE_PORT=$BR TAKT_SSH_CONFIG=$CFG nice -n 10 ./run-vm.sh $ARCH > /dev/null 2>&1)
  TAKT_SSH_CONFIG=$CFG TAKT_BRIDGE_PORT=$BR nice -n 10 qnx/scripts/run_on_vm.sh $ARCH > $O/$ARCH-suite.txt 2>&1
  log "$ARCH suite: $(grep -c '^PASS' $O/$ARCH-suite.txt) PASS, $(grep -c '^FAIL' $O/$ARCH-suite.txt) FAIL; $(grep 'exit codes' $O/$ARCH-suite.txt)"
  scp -q -F $CFG -o LogLevel=ERROR runs/build_campaign100k/$ARCH/takt-mgr qnxvm:$G/takt-mgr-sync
  ssh -F $CFG -o LogLevel=ERROR qnxvm "chmod +x $G/takt-mgr-sync"
  ssh -F $CFG -o LogLevel=ERROR qnxvm "cd $G && ./guest.sh frozen_disk ./takt-mgr" > $O/$ARCH-frozen-new.txt 2>&1
  log "$ARCH frozen disk, new takt-mgr (writer thread): $(grep -c '^PASS' $O/$ARCH-frozen-new.txt) PASS, $(grep -c '^FAIL' $O/$ARCH-frozen-new.txt) FAIL"
  ssh -F $CFG -o LogLevel=ERROR qnxvm "cd $G && ./guest.sh frozen_disk ./takt-mgr-sync" > $O/$ARCH-frozen-old.txt 2>&1
  log "$ARCH frozen disk, OLD synchronous takt-mgr (negative control): $(grep -c '^PASS' $O/$ARCH-frozen-old.txt) PASS, $(grep -c 'HUNG' $O/$ARCH-frozen-old.txt) HUNG"
  ssh -F $CFG -o LogLevel=ERROR qnxvm sync; kill $(cat $VM/output/qemu.pid) 2>/dev/null
done
log "ALL DONE"
