#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# run_on_vm.sh <aarch64le|x86_64> — host side (env: TAKT_SSH_CONFIG, TAKT_BRIDGE_PORT, TAKT_GUEST_ENV): copy the qcc-built binaries to the running QEMU guest,
# run every test suite there, check takt-bridge from the host through the 7070 port forward, and save
# the transcript to runs/qnx-<arch>-<timestamp>.log. Pass/fail only.
# Prereqs: binaries built (make ARCH=<arch> in qnx-build); guest booted (~/Desktop/ws/qnx/smoke/run-vm.sh <arch>).
set -u
ARCH=${1:?usage: run_on_vm.sh aarch64le|x86_64}
QNX=$(cd "$(dirname "$0")/.." && pwd)
REPO=$(cd "$QNX/.." && pwd)
SSHCFG=${TAKT_SSH_CONFIG:-$HOME/Desktop/ws/qnx/smoke/ssh/config}
G=/data/home/root/takt
PORT=${TAKT_BRIDGE_PORT:-7070}       # host-side forward of the guest's takt-bridge
GENV=${TAKT_GUEST_ENV:-}             # e.g. TAKT_GUEST_ENV=TAKT_SECPOL=1 on an image with the Takt security policy
GS="$GENV $G/guest.sh"
mkdir -p "$REPO/runs"
LOG="$REPO/runs/qnx-$ARCH-$(date +%Y%m%dT%H%M%S).log"
ssh_() { ssh -F "$SSHCFG" -o LogLevel=ERROR qnxvm "$@"; }

{
echo "# takt QNX tests, arch=$ARCH, $(date -u +%FT%TZ)"
echo "# guest: $(ssh_ uname -a)${GENV:+ ($GENV)}"
for f in "$QNX/build/$ARCH"/*; do [ -f "$f" ] || { echo "missing build/$ARCH"; exit 1; }; done
ssh_ "mkdir -p $G; slay -f takt-mgr plc-sim takt-bridge takt-faults 2>/dev/null; rm -f $G/*"   # nothing may hold the old binaries
scp -q -F "$SSHCFG" -o LogLevel=ERROR "$QNX/build/$ARCH"/* "$QNX/scripts/guest.sh" "qnxvm:$G/" || { echo "COPY FAILED"; exit 1; }
for f in "$QNX/build/$ARCH"/*; do   # verify every binary arrived intact
    want=$(wc -c < "$f" | tr -d ' '); got=$(ssh_ "wc -c < $G/$(basename "$f")" | tr -d ' ')
    [ "$want" = "$got" ] || { echo "COPY MISMATCH $(basename "$f"): $want vs $got"; exit 1; }
done
ssh_ "chmod +x $G/*"
echo "## file check"; ssh_ "cd $G && file takt-mgr 2>/dev/null || ls -l takt-mgr"

echo "## unit"; ssh_ "$GS unit"; U=$?
echo "## integration"; ssh_ "$GS start"; ssh_ "$GS integration"; I=$?

echo "## mac -> guest bridge (tcp 127.0.0.1:$PORT forwarded)"
M=0
macreq() {   # macreq "<request>" "<expected reply prefix>"
    local got
    got=$(printf '%s\n' "$1" | nc -w 5 127.0.0.1 "$PORT" | head -1)
    if [[ "$got" == "$2"* ]]; then echo "PASS mac_bridge: $1 -> $got"; else echo "FAIL mac_bridge: $1 -> '$got' (want $2)"; M=$((M+1)); fi
}
macreq "PING" "OK pong"
macreq "STATE" "OK state=IDLE"
macreq "BEGIN 900 0 1 60000 5000 1" "ERR EINVAL"            # no segment deadline: refused
macreq "BEGIN 900 0 1 60000 5000 1 30000" "ERR EINVAL"      # no retry budget (incomplete contract): refused
macreq "BEGIN 900 0 1 60000 5000 1 30000 2 1 3 1 0" "OK state=RUN"
macreq "CHECK 900 0 0 2 1 1 1" "OK state=DONE"
if [ -n "$GENV" ]; then   # policy image: the bridge may not RELEASE; the operator tool does
    macreq "RELEASE 900" "ERR EPERM"
    ssh_ "cd $G && on -T takt_ops_t ./takt-ctl release 900" | sed 's/^/  operator> /'
else
    macreq "RELEASE 900" "OK state=IDLE"
fi
macreq "HB 900" "ERR EPROTO"

echo "## mac python client (scripts/bridge_client.py --selftest)"
PY="$REPO/.venv/bin/python"; [ -x "$PY" ] || PY=python3
if [ -n "$GENV" ]; then
    "$PY" -I "$QNX/scripts/bridge_client.py" --port "$PORT" --selftest \
        --release-cmd "ssh -F $SSHCFG -o LogLevel=ERROR qnxvm 'cd $G && on -T takt_ops_t ./takt-ctl release {job}' >/dev/null"; Y=$?
else
    "$PY" -I "$QNX/scripts/bridge_client.py" --port "$PORT" --selftest; Y=$?
fi

echo "## demo"; ssh_ "$GS stop; $GS start >/dev/null; $GS demo"
echo "## slog2 (takt buffer)"; ssh_ "$GS slog" | tail -60
echo "## plugin"; ssh_ "$GS plugin"; P=$?
echo "## priority negative control"; ssh_ "$GS prio_control"; Q=$?
ssh_ "$GS stop"
echo "## exit codes: unit=$U integration=$I mac_bridge_failures=$M py_client=$Y plugin=$P prio_control=$Q"
} 2>&1 | tee "$LOG"
echo "log: $LOG"
