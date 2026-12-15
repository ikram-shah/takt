#!/bin/sh
# attack_matrix.sh — runs ON the guest: every attack in takt_attacks.h, N times, in each role; one JSON line per
# (role, attack). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
#   TAKT_SECPOL=1 ./attack_matrix.sh 200     image with the Takt policy (roles by type)
#   ./attack_matrix.sh 200                   image without a policy (roles by uid: the negative control)
# The cell's real trace is attacked only by the AI roles. Roles that are expected to hold privileges (the operator,
# the root login) attack a scratch copy, so a success there cannot destroy the evidence. Pass/fail counts only.
N=${1:-200}
D=$(cd "$(dirname "$0")" && pwd); cd "$D" || exit 1
T=$D/atk/atk_trace.jsonl; rm -rf "$D/atk" "$D/atk_scratch.jsonl"; mkdir -p "$D/atk"
SC=$D/atk_scratch.jsonl   # scratch copy for the privileged rows, outside the record's directory
O=$( [ -n "$TAKT_SECPOL" ] && echo "on -T takt_ops_t" )   # under the policy only operator types may read the record
./guest.sh start -I -T "$T" >/dev/null 2>&1
sleep 1
P=$(cat mgr.pid)
$O cp "$T" "$SC" 2>/dev/null || : > "$SC"
SC2=$D/atk/scratch_inherit.jsonl; $O cp "$T" "$SC2" 2>/dev/null   # a copy INSIDE the protected directory
A="./takt-attack -d /dev/takt -p $P -j 1 -n $N"
if [ -n "$TAKT_SECPOL" ]; then
    on -T takt_ops_t $A -T "$T" -A -U 1000 -r ai_user_typed
    on -T takt_ops_t $A -T "$T" -A -r ai_root_typed
    # the same root AI, but started with stdout on /data: it inherits a connection to the trace's filesystem server
    on -T takt_ops_t $A -T "$SC2" -A -r ai_root_typed_inherits_data_fd > "$D/inherit.out"; cat "$D/inherit.out"
    # the same route, and the verdict: can it hand takt-mgr a RESULT?
    on -T takt_ops_t $A -T "$SC2" -A -r ai_root_typed_inherits_data_fd -a result > "$D/inherit.out"; cat "$D/inherit.out"
    # inherited connections to TAKT itself: /dev/takt and its ctl node opened as the operator's type, then the process
    # becomes the AI (uid 1000, or root) and sends CONFIG / RELEASE / RESULT over them without opening anything
    for X in ctl_config release result; do
        on -T takt_ops_t $A -H -A -U 1000 -a $X -r ai_user_inherits_takt_conn
        on -T takt_ops_t $A -H -A -a $X -r ai_root_inherits_takt_conn
    done
    $O cp "$T" "$SC"; $A -T "$SC" -r launcher_root
    $O cp "$T" "$SC"; on -T takt_ops_t $A -T "$SC" -r operator
else
    # uid 1000 must be able to run the tool: copy it to a root-owned 755 directory (root's home is not enterable)
    mkdir -p /data/takt-atk && chmod 755 /data/takt-atk && cp takt-attack /data/takt-atk/ && chmod 755 /data/takt-atk/takt-attack
    on -u 1000:1000 /data/takt-atk/takt-attack -d /dev/takt -p $P -j 1 -n $N -T "$T" -r ai_user_untyped
    cp "$T" "$SC"; $A -T "$SC" -r ai_root_untyped
fi
if [ -n "$TAKT_SECPOL" ]; then
    # proof: the root AI that inherited a filesystem connection attacks the REAL record file (it can: see SECPOL.md);
    # the copy takt-mgr serves on the control channel must stay intact and still match takt-mgr's published head
    echo "# served copy before: $(on -T takt_ops_t ./takt-trace-verify /dev/takt/trace -c /dev/takt | head -1)"
    on -T takt_ops_t $A -T "$T" -A -r ai_root_inherits_vs_real_record -a trace_append > "$D/inherit2.out"; cat "$D/inherit2.out"
    on -T takt_ops_t $A -T "$T" -A -r ai_root_inherits_vs_real_record -a trace_truncate -n 1 > "$D/inherit3.out"; cat "$D/inherit3.out"
    echo "# record FILE after:    $($O ./takt-trace-verify "$T" -c /dev/takt | head -1)"
    echo "# served copy after:    $(on -T takt_ops_t ./takt-trace-verify /dev/takt/trace -c /dev/takt | head -1)"
fi
echo "# trace after the attacks:"
$O ./takt-trace-verify /dev/takt/trace -c /dev/takt | head -1   # the served copy (the file may have been attacked above)
grep "^secpol=" /dev/takt 2>/dev/null || on -T takt_ops_t ./takt-ctl state | grep "^secpol="
./guest.sh stop >/dev/null 2>&1
