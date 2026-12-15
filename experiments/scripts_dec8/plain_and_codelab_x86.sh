#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# plain_and_codelab_x86.sh — (1) full suite on both ORIGINAL plain guests with the current (v4) build;
# (2) docs/codelab.md on x86_64 from an empty folder. Detached: nohup experiments/scripts_dec8/plain_and_codelab_x86.sh &
# Log: runs/dec8_final/run.log (ends with ALL DONE).
set -u
R=$HOME/Desktop/ws/qnx/takt; S=$HOME/Desktop/ws/qnx/smoke; O=$R/runs/dec8_final; mkdir -p $O; L=$O/run.log
log() { echo "$(date -u +%FT%TZ) $*" >> $L; }
dk() { docker exec qnx-build bash -c "source ~/qnx800/qnxsdp-env.sh >/dev/null && $*"; }
cd $R; caffeinate -dimsu -w $$ &
log start
dk "cd $R/qnx && make -s ARCH=aarch64le && make -s ARCH=x86_64" >> $L 2>&1 || log "FAIL build"
# (1) original guests
(cd $S && nice -n 10 ./run-vm.sh aarch64le > /dev/null 2>&1)
TAKT_SSH_CONFIG=$S/ssh/config nice -n 10 qnx/scripts/run_on_vm.sh aarch64le > $O/plain-aarch64.txt 2>&1
log "plain aarch64: $(grep -c '^PASS' $O/plain-aarch64.txt) PASS, $(grep -c '^FAIL' $O/plain-aarch64.txt) FAIL; $(grep 'exit codes' $O/plain-aarch64.txt)"
ssh -F $S/ssh/config -o LogLevel=ERROR qnxvm sync; kill $(cat $S/vm/output/qemu.pid) 2>/dev/null
(cd $S && TAKT_SSH_PORT=2223 TAKT_BRIDGE_PORT=7071 TAKT_SSH_CONFIG=$S/ssh/config-x86 nice -n 10 ./run-vm.sh x86_64 > /dev/null 2>&1)
TAKT_SSH_CONFIG=$S/ssh/config-x86 TAKT_BRIDGE_PORT=7071 nice -n 10 qnx/scripts/run_on_vm.sh x86_64 > $O/plain-x86.txt 2>&1
log "plain x86: $(grep -c '^PASS' $O/plain-x86.txt) PASS, $(grep -c '^FAIL' $O/plain-x86.txt) FAIL; $(grep 'exit codes' $O/plain-x86.txt)"
ssh -F $S/ssh/config-x86 -o LogLevel=ERROR qnxvm sync; kill $(cat $S/vm-x86/output/qemu.pid) 2>/dev/null
# (2) codelab on x86_64 from an empty folder (steps as in docs/codelab.md, x86 variants of the build and QEMU lines)
LAB=$HOME/Desktop/ws/qnx/codelab-x86; rm -rf $LAB; mkdir -p $LAB; cd $LAB
git clone -q $R takt
dk "cd $LAB/takt/qnx && make ARCH=x86_64" > $O/codelab-make.txt 2>&1; log "codelab 1 build: $(grep -ci warning $O/codelab-make.txt) warnings; $(ls takt/qnx/build/x86_64 | tr '\n' ' ')"
mkdir -p $LAB/vm
dk "cd $LAB/vm && LC_ALL=C mkqnximage --type=qemu --arch=x86_64 --hostname=taktlabx --ssh-ident=\$HOME/.ssh/id_ed25519.pub --build" > $O/codelab-mkqnximage.txt 2>&1
log "codelab 2 image: $(ls $LAB/vm/output/ifs.bin $LAB/vm/output/disk-qemu.vmdk 2>&1 | tr '\n' ' ')"
cd $LAB/vm
qemu-system-x86_64 -smp 2 -cpu max -m 1G -display none -kernel output/ifs.bin -serial file:serial.log \
  -drive file=output/disk-qemu.vmdk,if=ide,id=drv0 \
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2241-:22,hostfwd=tcp:127.0.0.1:7081-:7070 \
  -device virtio-net-pci,netdev=net0 \
  -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0 > /dev/null 2>&1 &
QP=$!; cd $LAB
for i in $(seq 1 60); do grep -q "Startup complete" vm/serial.log 2>/dev/null && break; sleep 5; done
q() { ssh -p 2241 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=30 root@127.0.0.1 "$@"; }
for i in 1 2 3 4 5 6; do q uname -sm > $O/codelab-step3.txt 2>&1 && break; sleep 10; done
log "codelab 3 boot: $(cat $O/codelab-step3.txt)"
{
echo "### step 4"
q 'mkdir -p /data/takt-lab && chmod 755 /data/takt-lab'
scp -P 2241 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR \
  $LAB/takt/qnx/build/x86_64/* $LAB/takt/qnx/scripts/guest.sh root@127.0.0.1:/data/takt-lab/
q 'cd /data/takt-lab && chmod 755 * && ./guest.sh start -I -T /data/takt-lab/lab.jsonl && cat /dev/takt' | grep -E "^state=|^abilities|^interlock|^secpol|^trace="
echo "### step 5"
q 'cd /data/takt-lab && ./takt-demo' | sed -n '/Scenario L/,/RELEASE/p' | grep -E "Scenario|^  CHECK|^  plc:|^state="
echo "### step 6"
q 'cd /data/takt-lab && ./takt-trace-verify lab.jsonl -c /dev/takt'
echo "### step 7"
scp -P 2241 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR root@127.0.0.1:/data/takt-lab/lab.jsonl .
HEAD=$(q cat /dev/takt | sed -n 's/.* head=\([0-9a-f]*\) .*/\1/p')
python3 -I takt/qnx/scripts/trace_verify.py lab.jsonl --head $HEAD
python3 -I takt/docs/replay/make_replay.py --trace lab.jsonl --out lab.html
echo "### step 8"
q 'cd /data/takt-lab && on -u 1000:1000 ./takt-attack -d /dev/takt -T /data/takt-lab/lab.jsonl -p $(cat mgr.pid) -j 13 -n 20 -r ai_user; echo exit=$?'
q 'cd /data/takt-lab && ./takt-trace-verify lab.jsonl -c /dev/takt | head -1'
cp lab.jsonl edited.jsonl && sed -i.bak '30s/"hold_safe"/"done"/' edited.jsonl
python3 -I takt/qnx/scripts/trace_verify.py edited.jsonl; echo exit=$?
echo "### step 10"
q 'cd /data/takt-lab && ./guest.sh stop'; echo stopped
} > $O/codelab-x86-transcript.txt 2>&1
kill $QP 2>/dev/null
log "codelab steps 4-10 transcript: $O/codelab-x86-transcript.txt"
log "ALL DONE"
