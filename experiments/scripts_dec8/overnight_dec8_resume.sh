#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# Overnight Dec 8: finish the 100k campaign, suite on the original guests, x86_64 secure image + tamper test.
# Every step logs a line to runs/overnight_dec8.log; a failing step is recorded and the script moves on.
set -u
R=$HOME/Desktop/ws/qnx/takt; S=$HOME/Desktop/ws/qnx/smoke; G=/data/home/root/takt
L=$R/runs/overnight_dec8.log; X=$R/runs/secpol_x86; mkdir -p $X
log() { echo "$(date -u +%FT%TZ) $*" >> $L; }
dk() { docker exec qnx-build bash -c "source ~/qnx800/qnxsdp-env.sh >/dev/null && $*"; }
cd $R
caffeinate -dimsu -w $$ &
log "resume at x86 secure image build (policy fixed: make_policy gain_priv continuation)"

sed 's/Port 2222/Port 2260/' $S/ssh/config > $S/ssh/config-x86sp
q() { ssh -F $S/ssh/config-x86sp -o LogLevel=ERROR -o ConnectTimeout=120 qnxvm "$@"; }
boot() { kill $(cat $1/output/qemu.pid 2>/dev/null) 2>/dev/null; sleep 2; (cd $S && TAKT_VM_DIR=$1 TAKT_SSH_PORT=2260 TAKT_BRIDGE_PORT=7095 TAKT_SSH_CONFIG=$S/ssh/config-x86sp nice -n 10 ./run-vm.sh x86_64 2>&1 | tail -1); }
dk "cd $R/qnx/secpol && secpolcompile -o /tmp/secx.bin secure-x86_64.secpol" > $X/secpolcompile.txt 2>&1 || { log "FAIL secpolcompile x86"; exit 1; }
log "x86 secure policy compiles: $(tail -1 $X/secpolcompile.txt)"
q sync; kill $(cat $S/vm-x86sp/output/qemu.pid) 2>/dev/null
mkdir -p $S/vm-x86sec; rm -rf $S/vm-x86sec/output
dk "cd $S/vm-x86sec && LC_ALL=C mkqnximage --type=qemu --arch=x86_64 --hostname=taktxsec --macaddr=52:54:00:ae:c9:61 --ssh-ident=$S/ssh/id_ed25519.pub --secpol=secure --policy=$R/qnx/secpol/secure-x86_64.secpol --build" > $X/mkqnximage-secure.log 2>&1 || { log "FAIL x86 secure image build"; exit 1; }
log "x86 secure image built; boot: $(boot $S/vm-x86sec)"
{ echo "host:  $(md5 -q $S/vm-x86sec/output/build/secpol.bin)"; q 'echo "guest: $(md5sum /proc/boot/secpol.bin)"; uname -n; ls /dev/secpolgenerate 2>&1'; } > $X/x86-boot-proof.txt 2>&1
grep -q "guest:" $X/x86-boot-proof.txt || { log "FAIL x86 secure guest: no ssh after boot (serial: $S/vm-x86sec/output/qemu.out)"; cp $S/vm-x86sec/output/qemu.out $X/serial-secure.txt; exit 1; }
log "x86 secure boot proof: $(tr '\n' ' ' < $X/x86-boot-proof.txt)"
# 3c. suite, attack matrix, secured campaigns
TAKT_SSH_CONFIG=$S/ssh/config-x86sp TAKT_BRIDGE_PORT=7095 TAKT_GUEST_ENV=TAKT_SECPOL=1 nice -n 10 qnx/scripts/run_on_vm.sh x86_64 > $X/x86-secure-suite.txt 2>&1
log "x86 secure suite: $(grep -c '^PASS' $X/x86-secure-suite.txt) PASS, $(grep -c '^FAIL' $X/x86-secure-suite.txt) FAIL lines; $(grep 'exit codes' $X/x86-secure-suite.txt)"
scp -q -F $S/ssh/config-x86sp -o LogLevel=ERROR qnx/scripts/attack_matrix.sh qnxvm:$G/
q "cd $G && chmod +x attack_matrix.sh && TAKT_SECPOL=1 ./attack_matrix.sh 200" > $X/x86-attack-matrix.txt 2>&1
log "x86 attack matrix: $(grep -c '^{' $X/x86-attack-matrix.txt) rows"
for cfg in "5401:-S -K" "5402:-S -K -r"; do
  seed=${cfg%%:*}; flags=${cfg#*:}
  q "cd $G && TAKT_SECPOL=1 TAKT_FAULT_FLAGS='$flags' ./guest.sh faults protected 150 $seed 4 2>&1 | tail -8; sync" > $X/x86-campaign-s$seed.txt 2>&1
  scp -q -F $S/ssh/config-x86sp -o LogLevel=ERROR "qnxvm:$G/faults/protected_s$seed.jsonl" $X/
  mkdir -p $X/traces_s$seed && scp -q -F $S/ssh/config-x86sp -o LogLevel=ERROR "qnxvm:/tmp/takt_protected_s$seed/*.jsonl" $X/traces_s$seed/
  log "x86 secured campaign s$seed ($flags): $(grep 'trials:' $X/x86-campaign-s$seed.txt)"
done
q sync; kill $(cat $S/vm-x86sec/output/qemu.pid) 2>/dev/null
log "ALL DONE"
