#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# checker_on_qnx.sh — the verdict from a real checker process on the QNX guest, VALIDATION split (HSR, frozen config
# d8ae9b7784b7362b exported by tools/export_hsr_checker.py into runs/checker_on_qnx/). Both security-policy images:
# fresh images from the owner's SDP, boot proof, the full suite (it also loads the current build), then checker-proc
# (tools/checker_proc.c) on the 20 rows, the record pulled and verified. Sealed data is never read. Counts only.
set -u
R=$HOME/Desktop/ws/qnx/takt; S=$HOME/Desktop/ws/qnx/smoke; O=$R/runs/checker_on_qnx_guest
mkdir -p $O; L=$O/run.log
log() { echo "$(date -u +%FT%TZ) $*" >> $L; }
dk() { docker exec qnx-build bash -c "source ~/qnx800/qnxsdp-env.sh >/dev/null && $*"; }
cd $R; caffeinate -dimsu -w $$ &
log "start 8a secure images"
for f in secure-aarch64.secpol secure-x86_64.secpol; do   # never build an image from a policy that does not compile
  r=$(dk "cd ${R/\/Users\//\/home\/}/qnx/secpol && secpolcompile -o /tmp/gate.bin $f" 2>&1 | tail -1)
  case "$r" in "0 errors"*) log "policy $f: $r" ;; *) log "FAIL policy $f: $r"; exit 1 ;; esac
done
one() {
  ARCH=$1
  if [ $ARCH = aarch64le ]; then VM=$S/vm-sec3; PORT=2224; BR=7072; MAC=52:54:00:ae:c9:43; POL=secure-aarch64.secpol; HN=taktsec3
  else VM=$S/vm-x86sec3; PORT=2260; BR=7095; MAC=52:54:00:ae:c9:62; POL=secure-x86_64.secpol; HN=taktxsec3; fi
  CFG=$S/ssh/config-v3-$ARCH; sed "s/Port 2222/Port $PORT/" $S/ssh/config > $CFG
  q() { ssh -F $CFG -o LogLevel=ERROR -o ConnectTimeout=120 qnxvm "$@"; }
  for p in $(pgrep -f qemu-system); do ps -o command= -p $p | grep -q "hostfwd=tcp:127.0.0.1:$PORT-" && kill $p; done; sleep 2
  mkdir -p $VM; rm -rf $VM/output
  H=${VM/\/Users\//\/home\/}; RR=${R/\/Users\//\/home\/}; SS=${S/\/Users\//\/home\/}
  dk "cd $H && LC_ALL=C mkqnximage --type=qemu --arch=$ARCH --hostname=$HN --macaddr=$MAC --ssh-ident=$SS/ssh/id_ed25519.pub --secpol=secure --policy=$RR/qnx/secpol/$POL --build" > $O/mkqnximage-$ARCH.log 2>&1 || { log "FAIL $ARCH image build"; return; }
  (cd $S && TAKT_VM_DIR=$VM TAKT_SSH_PORT=$PORT TAKT_BRIDGE_PORT=$BR TAKT_SSH_CONFIG=$CFG ./run-vm.sh $ARCH > /dev/null 2>&1)
  { echo "host:  $(md5 -q $VM/output/build/secpol.bin)"; q 'echo "guest: $(md5sum /proc/boot/secpol.bin)"; uname -n'; } > $O/$ARCH-boot-proof.txt 2>&1
  h=$(awk '/^host:/{print $2}' $O/$ARCH-boot-proof.txt); g=$(awk '/^guest:/{print $2}' $O/$ARCH-boot-proof.txt)
  [ -n "$g" ] && [ "$h" = "$g" ] || { log "FAIL $ARCH boot proof ($g vs $h)"; cp $VM/output/qemu.out $O/$ARCH-serial.txt 2>/dev/null; return; }
  log "$ARCH boot proof: policy md5 $h matches"
  TAKT_SSH_CONFIG=$CFG TAKT_BRIDGE_PORT=$BR TAKT_GUEST_ENV=TAKT_SECPOL=1 qnx/scripts/run_on_vm.sh $ARCH > $O/$ARCH-suite.txt 2>&1
  log "$ARCH suite: $(grep -c '^PASS' $O/$ARCH-suite.txt) PASS, $(grep -c '^FAIL' $O/$ARCH-suite.txt) FAIL lines; $(grep 'exit codes' $O/$ARCH-suite.txt)"
  # the 20 validation rows and the exported parameters (not in the repo) go to this guest only
  scp -q -F $CFG -o LogLevel=ERROR $R/runs/checker_on_qnx/hsr_logreg.params $R/runs/checker_on_qnx/rows20.txt qnxvm:/data/home/root/takt/
  TP=$(python3 -c "import json;print(json.load(open('$R/runs/checker_on_qnx/export.json'))['operating_point']['t_pass'])")
  TF=$(python3 -c "import json;print(json.load(open('$R/runs/checker_on_qnx/export.json'))['operating_point']['t_fail'])")
  q "cd /data/home/root/takt && mkdir -p coq && rm -f coq/* && TAKT_SECPOL=1 ./guest.sh start -T /data/home/root/takt/coq/trace.jsonl >/dev/null 2>&1; sleep 1; on -T takt_ops_t ./checker-proc ./libtakt_hsr_logreg_checker.so hsr_logreg.params rows20.txt $TP $TF" > $O/$ARCH-checker.txt 2>&1
  q "cd /data/home/root/takt && sleep 2; on -T takt_ops_t cat coq/trace.jsonl" > $O/$ARCH-trace.jsonl 2>/dev/null
  q "cd /data/home/root/takt && on -T takt_ops_t ./takt-trace-verify coq/trace.jsonl -c /dev/takt; TAKT_SECPOL=1 ./guest.sh stop" > $O/$ARCH-verify.txt 2>&1
  q "cd /data/home/root/takt && rm -f hsr_logreg.params rows20.txt"
  log "$ARCH checker: $(tail -1 $O/$ARCH-checker.txt); record: $(grep -m1 records= $O/$ARCH-verify.txt)"
  q sync; kill $(cat $VM/output/qemu.pid) 2>/dev/null
}
one aarch64le & a=$!; one x86_64 & b=$!; wait $a $b
log "ALL DONE"
