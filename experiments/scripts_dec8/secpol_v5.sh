#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# secpol_v3.sh — policy v3 (trace owned by takt-mgr's uid, 0600 in a 0700 dir; iofunc/exec+read only for operator,
# harness and launcher types) on both architectures: secure image, md5 proof, suite, attack matrix, secured campaigns.
# Detached: nohup experiments/scripts_dec8/secpol_v3.sh &   Log: runs/secpol_v3/run.log (ends with ALL DONE or FAIL)
set -u
R=$HOME/Desktop/ws/qnx/takt; S=$HOME/Desktop/ws/qnx/smoke; G=/data/home/root/takt; O=$R/runs/secpol_v5
mkdir -p $O; L=$O/run.log
log() { echo "$(date -u +%FT%TZ) $*" >> $L; }
dk() { docker exec qnx-build bash -c "source ~/qnx800/qnxsdp-env.sh >/dev/null && $*"; }
cd $R; caffeinate -dimsu -w $$ &
log "start v5 (v4 + read-only served copy of the record on the control channel)"
for pf in $S/vm-x86/output/qemu.pid $S/vm-x86sec/output/qemu.pid; do kill $(cat $pf) 2>/dev/null; done; sleep 3
dk "cd $R/qnx && make -s ARCH=aarch64le && make -s ARCH=x86_64" >> $L 2>&1 || { log "FAIL build"; exit 1; }
# gate: never build an image from a policy that does not compile
for f in secure-aarch64.secpol secure-x86_64.secpol; do
  r=$(dk "cd $R/qnx/secpol && secpolcompile -o /tmp/gate.bin $f" 2>&1 | tail -1)
  case "$r" in "0 errors"*) log "policy $f: $r" ;; *) log "FAIL policy $f does not compile: $r"; exit 1 ;; esac
done
for ARCH in aarch64le x86_64; do
  if [ $ARCH = aarch64le ]; then VM=$S/vm-sec3; PORT=2224; BR=7072; MAC=52:54:00:ae:c9:43; POL=secure-aarch64.secpol; HN=taktsec3
  else VM=$S/vm-x86sec3; PORT=2260; BR=7095; MAC=52:54:00:ae:c9:62; POL=secure-x86_64.secpol; HN=taktxsec3; fi
  CFG=$S/ssh/config-v3-$ARCH; sed "s/Port 2222/Port $PORT/" $S/ssh/config > $CFG
  q() { ssh -F $CFG -o LogLevel=ERROR -o ConnectTimeout=120 qnxvm "$@"; }
  # stop any guest still listening on this port (a deleted output/ dir loses its qemu.pid)
  for p in $(pgrep -f qemu-system); do ps -o command= -p $p | grep -q "hostfwd=tcp:127.0.0.1:$PORT-" && kill $p; done; sleep 2
  mkdir -p $VM; rm -rf $VM/output
  dk "cd $VM && LC_ALL=C mkqnximage --type=qemu --arch=$ARCH --hostname=$HN --macaddr=$MAC --ssh-ident=$S/ssh/id_ed25519.pub --secpol=secure --policy=$R/qnx/secpol/$POL --build" > $O/mkqnximage-$ARCH.log 2>&1 || { log "FAIL $ARCH image build"; continue; }
  (cd $S && TAKT_VM_DIR=$VM TAKT_SSH_PORT=$PORT TAKT_BRIDGE_PORT=$BR TAKT_SSH_CONFIG=$CFG nice -n 10 ./run-vm.sh $ARCH > /dev/null 2>&1)
  { echo "host:  $(md5 -q $VM/output/build/secpol.bin)"; q 'echo "guest: $(md5sum /proc/boot/secpol.bin)"; uname -n; ls /dev/secpolgenerate 2>&1'; } > $O/$ARCH-boot-proof.txt 2>&1
  grep -q "guest:" $O/$ARCH-boot-proof.txt || { log "FAIL $ARCH no ssh after boot"; cp $VM/output/qemu.out $O/$ARCH-serial.txt; continue; }
  log "$ARCH boot proof: $(tr '\n' ' ' < $O/$ARCH-boot-proof.txt)"
  h=$(awk '/^host:/{print $2}' $O/$ARCH-boot-proof.txt); g=$(awk '/^guest:/{print $2}' $O/$ARCH-boot-proof.txt)
  [ "$h" = "$g" ] || { log "FAIL $ARCH: guest runs a different policy than the one built ($g vs $h)"; continue; }
  TAKT_SSH_CONFIG=$CFG TAKT_BRIDGE_PORT=$BR TAKT_GUEST_ENV=TAKT_SECPOL=1 nice -n 10 qnx/scripts/run_on_vm.sh $ARCH > $O/$ARCH-suite.txt 2>&1
  log "$ARCH suite: $(grep -c '^PASS' $O/$ARCH-suite.txt) PASS, $(grep -c '^FAIL' $O/$ARCH-suite.txt) FAIL lines; $(grep 'exit codes' $O/$ARCH-suite.txt)"
  scp -q -F $CFG -o LogLevel=ERROR qnx/scripts/attack_matrix.sh qnxvm:$G/
  q "cd $G && chmod +x attack_matrix.sh && TAKT_SECPOL=1 ./attack_matrix.sh 200" > $O/$ARCH-attack-matrix.txt 2>&1
  log "$ARCH matrix: $(grep -c '^{' $O/$ARCH-attack-matrix.txt) rows"
  for cfg in "61:-S -K" "62:-S -K -r"; do
    seed=$([ $ARCH = aarch64le ] && echo 55 || echo 56)${cfg%%:*}; flags=${cfg#*:}
    q "cd $G && TAKT_SECPOL=1 TAKT_FAULT_FLAGS='$flags' ./guest.sh faults protected 150 $seed 4 2>&1 | tail -8; sync" > $O/$ARCH-campaign-s$seed.txt 2>&1
    scp -q -F $CFG -o LogLevel=ERROR "qnxvm:$G/faults/protected_s$seed.jsonl" $O/$ARCH-protected_s$seed.jsonl
    mkdir -p $O/$ARCH-traces_s$seed && q "cd /tmp/takt_protected_s$seed && on -T takt_ops_t cat takt0.jsonl" > $O/$ARCH-traces_s$seed/takt0.jsonl
    for c in 1 2 3; do q "on -T takt_ops_t cat /tmp/takt_protected_s$seed/takt$c.jsonl" > $O/$ARCH-traces_s$seed/takt$c.jsonl; done
    log "$ARCH secured campaign s$seed ($flags): $(grep 'trials:' $O/$ARCH-campaign-s$seed.txt)"
  done
  q sync; kill $(cat $VM/output/qemu.pid) 2>/dev/null
done
log "ALL DONE"
