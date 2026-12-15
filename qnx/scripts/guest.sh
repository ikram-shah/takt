#!/bin/sh
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# guest.sh — runs ON the QNX guest, from the directory holding the takt binaries.
#   guest.sh start [mgr args]   start plc-sim, takt-mgr, takt-bridge (in that order)
#   guest.sh stop               stop them
#   guest.sh unit               test_core + test_checker
#   guest.sh integration        test_integration (needs a fresh 'start')
#   guest.sh plugin             restart takt-mgr with the example checker plugin and check it loaded
#   guest.sh demo               takt-demo state trace (needs a fresh 'start')
#   guest.sh slog               slog2info -b takt
#   TAKT_SECPOL=1 guest.sh ...  on an image with the Takt security policy: start every process with its policy
#                               type (on -T), and the integration test as the operator tool
#   TAKT_FAULT_FLAGS="-S -K"     extra takt-faults flags for `faults` (-S: AI takes the policy type takt_ai_t)
#   TAKT_RESTARTER=slm|loop      `faults`: restart each cell's takt-mgr when it dies: QNX slm (System Launch and
#                                Monitor, ./slm copied from the SDP; repair=restart) or a plain respawn loop
D=$(cd "$(dirname "$0")" && pwd)
cd "$D" || exit 1
ty() { [ -n "$TAKT_SECPOL" ] && echo "on -T $1"; }   # "on -T <type>" under the policy, nothing otherwise
# under the policy, the supervisor and the PLC also leave uid 0 after set-up (own uids), so a root AI cannot signal them
MU=${TAKT_SECPOL:+-U 610}; PU=${TAKT_SECPOL:+-U 611 -S 610}

svc_stop() {
    for p in bridge mgr plc; do
        [ -f "$p.pid" ] && kill "$(cat $p.pid)" 2>/dev/null
        rm -f "$p.pid"
    done
    sleep 1
}
svc_start() {
    svc_stop
    $(ty plc_t) ./plc-sim $PU > plc.log 2>&1 &
    echo $! > plc.pid
    sleep 1
    $(ty takt_mgr_t) ./takt-mgr -t 20 $MU "$@" > mgr.log 2>&1 &
    echo $! > mgr.pid
    sleep 1
    $(ty takt_bridge_t) ./takt-bridge > bridge.log 2>&1 &
    echo $! > bridge.pid
    sleep 1
    ls -l /dev/takt /dev/takt/plc
}

case "$1" in
start) shift; svc_start "$@" ;;
stop) svc_stop ;;
unit)
    ./test_core; a=$?
    ./test_checker "$D/libtakt_example_checker.so" "$D/libtakt_gbm_checker.so"; b=$?
    ./test_trace /tmp; c=$?
    exit $((a + b + c))
    ;;
integration) $(ty takt_ops_t) ./test_integration ;;
plugin)
    svc_stop
    $(ty plc_t) ./plc-sim $PU > plc.log 2>&1 & echo $! > plc.pid
    sleep 1
    $(ty takt_mgr_t) ./takt-mgr -t 20 $MU -c "$D/libtakt_example_checker.so" > mgr.log 2>&1 & echo $! > mgr.pid
    sleep 1
    if grep -q "checker=example_mean" /dev/takt; then echo "PASS plugin_loaded_by_takt_mgr"; r=0
    else echo "FAIL plugin_loaded_by_takt_mgr"; cat /dev/takt; cat mgr.log; r=1; fi
    ./takt-mgr -t 20 -c /nonexistent.so > bad.log 2>&1
    if [ $? -ne 0 ] && grep -q "dlopen" bad.log; then echo "PASS bad_plugin_rejected_at_start"
    else echo "FAIL bad_plugin_rejected_at_start"; cat bad.log; r=$((r + 1)); fi
    svc_stop
    exit $r
    ;;
prio_control)
    # negative control: same CPU-load test with the watchdog pulse NOT boosted (-P 0 = inherit priority 10).
    # Expected result: the test FAILS (the cell is still in RUN when the priority-15 load ends).
    # The lease is off here (-L 0): with it on, plc-sim's own lease thread stops the line anyway (checked below).
    svc_start -P 0 -L 0 >/dev/null
    $(ty takt_ops_t) ./test_integration watchdog_fires_under_cpu_load > prio_control.log 2>&1
    sed "s/^/  control> /" prio_control.log   # inner output: an expected FAIL here is the point
    svc_stop
    # pass only for the specific expected failure: hog 0 found the cell still in RUN when its load ended
    if grep -q "hog 0 exit 1:" prio_control.log; then echo "PASS prio_control_unboosted_watchdog_is_starved"; c=0
    else echo "FAIL prio_control_unboosted_watchdog_is_starved (see output above)"; c=1; fi
    # same starved watchdog, lease on (default): plc-sim stops the line during the load, takt-mgr then holds (lease)
    svc_start -P 0 >/dev/null
    $(ty takt_ops_t) ./test_integration watchdog_fires_under_cpu_load > prio_lease.log 2>&1
    sed "s/^/  lease> /" prio_lease.log
    if grep -q "hog 0 exit 0:" prio_lease.log && grep -q "RUN->HOLD_SAFE (lease" /dev/takt && grep -q "lease_lapsed=1" /dev/takt; then
        echo "PASS prio_lease_stops_line_without_watchdog"
    else echo "FAIL prio_lease_stops_line_without_watchdog"; cat /dev/takt /dev/takt/plc; c=$((c + 1)); fi
    svc_stop
    exit $c
    ;;
faults)
    # guest.sh faults <mode> <trials_per_cell> <seed> [cells]
    #   mode protected      : takt-mgr -I (interlock), operator-only RELEASE, plc-sim privileged actuation
    #   mode no_interlock   : as protected but without -I
    #   mode no_privilege   : as protected but takt-mgr -A (anyone may RELEASE) and plc-sim -A (anyone may actuate)
    mode=$2; per=$3; seed=$4; cells=${5:-4}
    case $mode in
        protected)    MGR="-I"; PLC="" ;;
        no_interlock) MGR="";   PLC="" ;;
        no_privilege) MGR="-I -A"; PLC="-A" ;;
        *) echo "unknown mode $mode"; exit 2 ;;
    esac
    svc_stop; for c in $(seq 0 $((cells - 1))); do [ -f cell$c.pids ] && kill $(cat cell$c.pids) 2>/dev/null; rm -f cell$c.pids; done; sleep 1
    TD=/tmp/takt_${mode}_s${seed}; mkdir -p faults; rm -rf $TD; mkdir -m 755 $TD   # root-owned trace directory (RAM)
    for c in $(seq 0 $((cells - 1))); do
        $(ty plc_t) ./plc-sim $PLC $PU -d /dev/takt$c/plc > faults/plc$c.log 2>&1 & p1=$!
        sleep 1
        if [ "$TAKT_RESTARTER" = slm ]; then   # QNX's launcher restarts takt-mgr on any abnormal exit
            cat > /tmp/slm_takt$c.xml <<EOX
<SLM:system>
  <SLM:component name="takt-mgr$c">
    <SLM:command>$D/takt-mgr</SLM:command>
    <SLM:args>-t 20 $MU $MGR -d /dev/takt$c -T $TD/takt$c.jsonl</SLM:args>
    <SLM:repair>restart</SLM:repair>
    <SLM:stderr iomode="a">$D/faults/mgr$c.log</SLM:stderr>
  </SLM:component>
</SLM:system>
EOX
            ./slm -b 0 -R 1000/min -n /dev/slm$c /tmp/slm_takt$c.xml > faults/slm$c.log 2>&1 & p2=$!
        elif [ "$TAKT_RESTARTER" = loop ]; then
            ( while :; do $(ty takt_mgr_t) ./takt-mgr -t 20 $MU $MGR -d /dev/takt$c -T $TD/takt$c.jsonl >> faults/mgr$c.log 2>&1; sleep 0.1; done ) & p2=$!
        else
            $(ty takt_mgr_t) ./takt-mgr -t 20 $MU $MGR -d /dev/takt$c -T $TD/takt$c.jsonl > faults/mgr$c.log 2>&1 & p2=$!
        fi
        sleep 1
        $(ty takt_bridge_t) ./takt-bridge -d /dev/takt$c -p $((7071 + c)) -u 1000 > faults/bridge$c.log 2>&1 & p3=$!
        echo "$p1 $p2 $p3" > cell$c.pids
    done
    sleep 1
    out=faults/${mode}_s${seed}.jsonl; rm -f $out.*
    hp=""
    for c in $(seq 0 $((cells - 1))); do
        $(ty takt_world_t) ./takt-faults -d /dev/takt$c -p $((7071 + c)) -n $per -s $((seed * 100 + c)) -o $out.$c \
            $TAKT_FAULT_FLAGS > faults/h$c.log 2>&1 &
        hp="$hp $!"
    done
    for p in $hp; do wait $p; done      # only the harnesses (a bare `wait` would also wait for the cell daemons)
    cat $out.* > $out; rm -f $out.*
    for c in $(seq 0 $((cells - 1))); do $(ty takt_ops_t) ./takt-trace-verify $TD/takt$c.jsonl -c /dev/takt$c | sed "s/^/trace$c: /"; done
    for c in $(seq 0 $((cells - 1))); do kill $(cat cell$c.pids) 2>/dev/null; rm -f cell$c.pids; done
    [ -n "$TAKT_RESTARTER" ] && { slay -f slm 2>/dev/null; sleep 1; slay -f takt-mgr 2>/dev/null; }   # restarted mgrs too
    for c in $(seq 0 $((cells - 1))); do cat faults/h$c.log; done; echo "traces kept in $TD"   # this run's cells only
    echo "trials: $(wc -l < $out)  fail lines: $(grep -c '"pass":0' $out)"
    ;;
frozen_disk)
    # guest.sh frozen_disk [takt-mgr binary]: the trace goes to takt-sink, whose writes never return (a frozen disk).
    # PASS when jobs still complete and the watchdog still holds the cell safe, i.e. the decision path does not wait
    # for the disk. Run it with an old synchronous-trace takt-mgr as the negative control (expected: HUNG).
    MGR=${2:-./takt-mgr}
    svc_stop; slay -f takt-sink 2>/dev/null
    ./takt-sink /dev/takt-sink & echo $! > sink.pid
    sleep 1
    ./plc-sim > plc.log 2>&1 & echo $! > plc.pid
    sleep 1
    $MGR -t 20 -T /dev/takt-sink > mgr.log 2>&1 & echo $! > mgr.pid
    sleep 1
    r=0
    for t in happy_path_commit_done watchdog_hold_safe_when_heartbeats_stop check_adaptive_rollback; do
        ./test_integration $t > fd_$t.log 2>&1 & p=$!
        i=0; while kill -0 $p 2>/dev/null && [ $i -lt 30 ]; do sleep 1; i=$((i + 1)); done
        if kill -0 $p 2>/dev/null; then echo "FAIL frozen_disk_$t (HUNG: the supervisor waited for the disk)"; kill -9 $p; r=$((r + 1))
        elif grep -q "^PASS $t" fd_$t.log; then echo "PASS frozen_disk_$t"
        else echo "FAIL frozen_disk_$t"; cat fd_$t.log; r=$((r + 1)); fi
    done
    # (a hung supervisor would block this read too: give it 3 s)
    (grep -E "^state=|records=" /dev/takt 2>/dev/null | sed 's/^/  /' &) ; sleep 3
    kill $(cat mgr.pid) $(cat plc.pid) $(cat sink.pid) 2>/dev/null; rm -f mgr.pid plc.pid sink.pid
    exit $r
    ;;
demo) $(ty takt_ops_t) ./takt-demo ;;   # the demo plays the world and the operator
slog) slog2info -b takt ;;
*) echo "usage: $0 start|stop|unit|integration|plugin|prio_control|demo|slog"; exit 2 ;;
esac
