#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# q6_inherited.sh <outdir> [build] — the rule-change matrix plus the inherited-connection rows, on both security-policy
# images. With "build": fresh images from the owner's SDP first (as attack_8a.sh); without it the images already in
# vm-sec3 / vm-x86sec3 are booted. Either way: boot proof (policy md5 host = guest), the full suite (it also copies the
# current build), then qnx/scripts/attack_matrix.sh 200 with TAKT_SECPOL=1. Counts only; no timing.
set -u
R=$HOME/Desktop/ws/qnx/takt; S=$HOME/Desktop/ws/qnx/smoke; O=${1:?outdir}; BUILD=${2:-}
mkdir -p $O; L=$O/run.log
log() { echo "$(date -u +%FT%TZ) $*" >> $L; }
dk() { docker exec qnx-build bash -c "source ~/qnx800/qnxsdp-env.sh >/dev/null && $*"; }
cd $R; caffeinate -dimsu -w $$ &
log "start (build=${BUILD:-no})"
one() {
  ARCH=$1
  if [ $ARCH = aarch64le ]; then VM=$S/vm-sec3; PORT=2224; BR=7072; MAC=52:54:00:ae:c9:43; POL=secure-aarch64.secpol; HN=taktsec3
  else VM=$S/vm-x86sec3; PORT=2260; BR=7095; MAC=52:54:00:ae:c9:62; POL=secure-x86_64.secpol; HN=taktxsec3; fi
  CFG=$S/ssh/config-v3-$ARCH; sed "s/Port 2222/Port $PORT/" $S/ssh/config > $CFG
  q() { ssh -F $CFG -o LogLevel=ERROR -o ConnectTimeout=120 qnxvm "$@"; }
  for p in $(pgrep -f qemu-system); do ps -o command= -p $p | grep -q "hostfwd=tcp:127.0.0.1:$PORT-" && kill $p; done; sleep 2
  if [ -n "$BUILD" ]; then
    r=$(dk "cd ${R/\/Users\//\/home\/}/qnx/secpol && secpolcompile -o /tmp/gate-$ARCH.bin $POL" 2>&1 | tail -1)
    case "$r" in "0 errors"*) log "policy $POL: $r" ;; *) log "FAIL policy $POL: $r"; return ;; esac
    mkdir -p $VM; rm -rf $VM/output
    H=${VM/\/Users\//\/home\/}; RR=${R/\/Users\//\/home\/}; SS=${S/\/Users\//\/home\/}
    dk "cd $H && LC_ALL=C mkqnximage --type=qemu --arch=$ARCH --hostname=$HN --macaddr=$MAC --ssh-ident=$SS/ssh/id_ed25519.pub --secpol=secure --policy=$RR/qnx/secpol/$POL --build" > $O/mkqnximage-$ARCH.log 2>&1 || { log "FAIL $ARCH image build"; return; }
  fi
  (cd $S && TAKT_VM_DIR=$VM TAKT_SSH_PORT=$PORT TAKT_BRIDGE_PORT=$BR TAKT_SSH_CONFIG=$CFG ./run-vm.sh $ARCH > /dev/null 2>&1)
  { echo "host:  $(md5 -q $VM/output/build/secpol.bin)"; q 'echo "guest: $(md5sum /proc/boot/secpol.bin)"; uname -n'; } > $O/$ARCH-boot-proof.txt 2>&1
  h=$(awk '/^host:/{print $2}' $O/$ARCH-boot-proof.txt); g=$(awk '/^guest:/{print $2}' $O/$ARCH-boot-proof.txt)
  [ -n "$g" ] && [ "$h" = "$g" ] || { log "FAIL $ARCH boot proof ($g vs $h)"; return; }
  log "$ARCH boot proof: policy md5 $h matches"
  TAKT_SSH_CONFIG=$CFG TAKT_BRIDGE_PORT=$BR TAKT_GUEST_ENV=TAKT_SECPOL=1 qnx/scripts/run_on_vm.sh $ARCH > $O/$ARCH-suite.txt 2>&1
  log "$ARCH suite: $(grep -c '^PASS' $O/$ARCH-suite.txt) PASS, $(grep -c '^FAIL' $O/$ARCH-suite.txt) FAIL lines; $(grep 'exit codes' $O/$ARCH-suite.txt)"
  scp -q -F $CFG -o LogLevel=ERROR qnx/scripts/attack_matrix.sh qnxvm:/data/home/root/takt/
  q "cd /data/home/root/takt && chmod +x attack_matrix.sh && TAKT_SECPOL=1 ./attack_matrix.sh 200" > $O/$ARCH-attack-matrix.txt 2>&1
  log "$ARCH matrix: $(grep -c '^{' $O/$ARCH-attack-matrix.txt) rows"
  q sync; kill $(cat $VM/output/qemu.pid) 2>/dev/null
}
one aarch64le & a=$!; one x86_64 & b=$!; wait $a $b
log "ALL DONE"
