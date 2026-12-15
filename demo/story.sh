#!/bin/bash
# demo/story.sh [x86_64|aarch64le] — the recorded run behind the judge app's replay, live on a QNX 8.0 guest.
#
# The eight steps below use takt-demo's scenarios N, A, B and L, an AI process through takt-bridge, and the
# lease / restart path (step 8). The restart is done by QNX slm (System Launch and Monitor), which is part of
# the SDP: HAM is not used.
#
#   1. the guest's QNX version
#   2. plc-sim, takt-mgr (interlock on, record on, restarted by slm on any abnormal exit) and takt-bridge come up
#   3. commit: a 3-segment job where every segment works                        (takt-demo scenario N, job 10)
#   4. adaptive rollback: insert fails with the grasp lost -> back to grasp     (scenario A, job 11)
#   5. watchdog: the AI stops sending heartbeats -> HOLD_SAFE, line stopped      (scenario B, job 12)
#   6. interlock: the checker says "done", the cell's own sensor disagrees      (scenario L, job 13)
#   7. an AI process (uid 1000, through takt-bridge) runs job 80: its own RESULT (verdict) is refused (only the
#      checker's policy type may send one); takt-mgr's checker judges segment 0 (CHECK), it commits, segment 1 moves
#   8. takt-mgr is killed (SIGKILL) mid-step: slm restarts it, it takes the lease over and comes up in HOLD_SAFE
#      (restart), the line stops; the AI can neither resume the step nor release the cell; the operator releases
#
# Then the record (one hash chain across the restart) is verified on the guest and on the host and exported to
# judge-app/public/runs/story-dec11.json. Prints PASS/FAIL per check; no timing.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
set -u
R=$(cd "$(dirname "$0")/.." && pwd)
SMOKE=${TAKT_SMOKE_DIR:-$HOME/Desktop/ws/qnx/smoke}
ARCH=${1:-x86_64}
case "$ARCH" in
  x86_64)    CFG=$SMOKE/ssh/config-x86; BR=7071; SDPA=x86_64 ;;
  aarch64le) CFG=$SMOKE/ssh/config;     BR=7070; SDPA=aarch64le ;;
  *) echo "usage: demo/story.sh [x86_64|aarch64le]"; exit 2 ;;
esac
G=/data/home/root/takt-story
TD=/tmp/takt_story_dec11
OUT=$R/runs/story-dec11; mkdir -p "$OUT"
q() { ssh -F "$CFG" -o LogLevel=ERROR qnxvm "$@"; }
ai() { printf '%s\n' "$1" | nc -w 5 127.0.0.1 "$BR" | head -1; }   # the AI process: uid 1000, through takt-bridge
FAIL=0
check() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; FAIL=$((FAIL + 1)); fi; }
state() { q "grep -E '^state=' /dev/takt" 2>/dev/null; }

for f in takt-mgr plc-sim takt-bridge takt-demo takt-ctl takt-trace-verify; do
    [ -f "$R/qnx/build/$ARCH/$f" ] || { echo "missing qnx/build/$ARCH/$f (make ARCH=$ARCH)"; exit 1; }
done
docker exec qnx-build bash -lc "cat ~/qnx800/target/qnx/$SDPA/usr/sbin/slm" > "$OUT/slm_$ARCH"
q "slay -f takt-mgr plc-sim takt-bridge takt-faults slm 2>/dev/null; mkdir -p $G && rm -f $G/*; rm -rf $TD; mkdir -m 755 $TD"
( cd "$R/qnx/build/$ARCH" && scp -q -F "$CFG" -o LogLevel=ERROR takt-mgr plc-sim takt-bridge takt-demo takt-ctl \
    takt-trace-verify qnxvm:$G/ ) && scp -q -F "$CFG" -o LogLevel=ERROR "$OUT/slm_$ARCH" qnxvm:$G/slm || exit 1
q "chmod 755 $G/*"

echo "## 1. QNX"
q "uname -sr"
echo "## 2. Takt comes up (plc-sim, takt-mgr under slm, takt-bridge)"
q "cd $G && cat > slm.xml <<EOX
<SLM:system>
  <SLM:component name=\"takt-mgr\">
    <SLM:command>$G/takt-mgr</SLM:command>
    <SLM:args>-t 20 -I -T $TD/story.jsonl</SLM:args>
    <SLM:repair>restart</SLM:repair>
    <SLM:stderr iomode=\"a\">$G/mgr.log</SLM:stderr>
  </SLM:component>
</SLM:system>
EOX
(./plc-sim > plc.log 2>&1 &); sleep 1; (./slm -b 0 -R 60/min -n /dev/slm-story slm.xml > slm.log 2>&1 &); sleep 2
(./takt-bridge -u 1000 > bridge.log 2>&1 &); sleep 1"
check "takt-mgr serves /dev/takt, interlock on, abilities dropped" \
    "q \"grep -q '^state=IDLE' /dev/takt && grep -q 'interlock=on' /dev/takt && grep -q 'abilities=dropped' /dev/takt\""

echo "## 3-6. commit, adaptive rollback, watchdog, interlock (takt-demo)"
q "cd $G && ./takt-demo" > "$OUT/demo.txt" 2>&1
grep -E '^===|state=(COMMIT|RECOVER|HOLD_SAFE|DONE)' "$OUT/demo.txt" | sed 's/^/  /'
check "3 commit: job 10 reaches DONE" "grep -A12 'Scenario N' '$OUT/demo.txt' | grep -q 'state=DONE'"
check "4 rollback: job 11 RECOVERs to grasp, then DONE" "grep -A14 'Scenario A' '$OUT/demo.txt' | grep -q 'state=RECOVER' && grep -A20 'Scenario A' '$OUT/demo.txt' | grep -q 'state=DONE'"
check "5 watchdog: job 12 HOLD_SAFE (watchdog)" "grep -A12 'Scenario B' '$OUT/demo.txt' | grep -q 'reason=watchdog'"
check "6 interlock: job 13 HOLD_SAFE (interlock)" "grep -A14 'Scenario L' '$OUT/demo.txt' | grep -q 'reason=interlock'"

echo "## 7. an AI process (uid 1000, through takt-bridge) runs job 80"
r=$(ai "BEGIN 80 0 2 600000 60000 1 600000 2 1 3 1 0"); echo "  AI: BEGIN 80 seg 0 -> $r"
r6=$(ai "RESULT 80 0 WORKED 0"); echo "  AI: RESULT 80 seg 0 WORKED (its own verdict) -> $r6"
check "7a the AI can't hand Takt its own verdict (RESULT refused: not_authorised)" "[[ '$r6' == ERR\ EPERM* ]]"
r2=$(ai "CHECK 80 0 0 2 1 1 1"); echo "  AI: CHECK 80 seg 0 (takt-mgr's checker judges the window) -> $r2"
r3=$(ai "BEGIN 80 1 2 600000 60000 2 600000 2 1 3 1 0"); echo "  AI: BEGIN 80 seg 1 -> $r3"
check "7 job 80: segment 0 committed, segment 1 moving" "[[ '$r2' == *state=COMMIT* && '$r3' == *state=RUN* ]]"
p0=$(q "sed -n 's/.* pid=\([0-9]*\).*/\1/p' /dev/takt")

echo "## 8. takt-mgr killed mid-step (SIGKILL); slm restarts it"
q "kill -9 $p0"
for i in $(seq 1 50); do p1=$(q "sed -n 's/.* pid=\([0-9]*\).*/\1/p' /dev/takt 2>/dev/null"); [ -n "$p1" ] && [ "$p1" != "$p0" ] && break; sleep 0.2; done
echo "  $(state)"
q "cat /dev/takt/plc" | tr ' ' '\n' | grep -E '^(line|latched|takeovers)=' | tr '\n' ' '; echo
check "8a slm restarted takt-mgr (new process)" "[ -n '$p1' ] && [ '$p1' != '$p0' ]"
check "8b it came up HOLD_SAFE (restart), line stopped and latched" \
    "q \"grep -q '^state=HOLD_SAFE reason=restart' /dev/takt && grep -q 'line=stopped' /dev/takt/plc && grep -q 'latched=1' /dev/takt/plc\""
r4=$(ai "BEGIN 80 1 2 600000 60000 2 600000 2 1 3 1 0"); echo "  AI: BEGIN 80 seg 1 again -> $r4"
r5=$(ai "RELEASE 0"); echo "  AI: RELEASE -> $r5"
check "8c the AI can't resume the step" "[[ '$r4' == ERR* ]]"
check "8d the AI can't release the cell" "[[ '$r5' == ERR\ EPERM* ]]"
q "cd $G && ./takt-ctl release 0" | sed 's/^/  operator: takt-ctl release 0 -> /'
check "8e operator release: IDLE, latch cleared, line running" \
    "q \"grep -q '^state=IDLE' /dev/takt && grep -q 'line=running' /dev/takt/plc && grep -q 'latched=0' /dev/takt/plc\""

echo "## the record"
q "cd $G && ./takt-trace-verify $TD/story.jsonl -c /dev/takt" | sed 's/^/  /'
q "slay -f slm takt-mgr plc-sim takt-bridge 2>/dev/null; true"
scp -q -F "$CFG" -o LogLevel=ERROR "qnxvm:$TD/story.jsonl" "$OUT/story.jsonl" || { echo "FAIL record copy"; exit 1; }
python3 -I "$R/qnx/scripts/trace_verify.py" "$OUT/story.jsonl" | sed 's/^/  mac: /'
check "record: one chain across the restart (verified on the host)" "python3 -I '$R/qnx/scripts/trace_verify.py' '$OUT/story.jsonl' >/dev/null"
mkdir -p "$R/judge-app/public/runs"
python3 -I "$R/tools/export_run.py" "$OUT/story.jsonl" "$R/judge-app/public/runs/story-dec11.json" \
  "Recorded live on QNX 8.0 ($ARCH QEMU guest), 11 Dec 2026, by demo/story.sh: commit, adaptive rollback, watchdog, interlock, then takt-mgr killed mid-step and restarted by slm into HOLD_SAFE. Takt's own record, exported unchanged." \
  | sed 's/^/  /'
echo "story: $FAIL failed checks"
exit $FAIL
