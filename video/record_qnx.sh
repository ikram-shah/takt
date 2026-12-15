#!/bin/bash
# record_qnx.sh — one command for the QNX screen recording in the Takt video (about 40-60 s on screen).
#
#   video/record_qnx.sh              prepare the guest, wait for Enter, then clear the screen and run the demo
#   video/record_qnx.sh --no-wait    same, without waiting for Enter (for testing)
#   TAKT_REC_ARCH=aarch64le video/record_qnx.sh    use the aarch64le guest instead of x86_64 (slower)
#
# What it shows, all live on a QNX 8.0 QEMU guest:
#   1. the guest's QNX version, and Takt's resource manager /dev/takt coming up;
#   2. a short fault run: 1 cell x 8 trials of injected faults (seed 4242 covers all five kinds), each judged by plc-sim and the record;
#   3. the on-guest unit and integration test suites, ending on their pass line.
# Before the screen clears it boots the guest if needed (about 15 s) and copies the current qcc build to it.
# Pass/fail and counts of our own code only. Nothing private is printed: no host paths, keys or passwords
# (ssh uses the smoke guest's own throwaway key through its ssh config, never shown).
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
set -u
R=$(cd "$(dirname "$0")/.." && pwd)
SMOKE=${TAKT_SMOKE_DIR:-$HOME/Desktop/ws/qnx/smoke}
ARCH=${TAKT_REC_ARCH:-x86_64}
case "$ARCH" in
  x86_64)    VM=$SMOKE/vm-x86; CFG=$SMOKE/ssh/config-x86; PORT=2223; BR=7071 ;;
  aarch64le) VM=$SMOKE/vm;     CFG=$SMOKE/ssh/config;     PORT=2222; BR=7070 ;;
  *) echo "TAKT_REC_ARCH must be x86_64 or aarch64le"; exit 2 ;;
esac
G=/data/home/root/takt
SEED=4242
WAIT=1; [ "${1:-}" = "--no-wait" ] && WAIT=0
CTL=/tmp/takt-rec-$$.sock   # one reused ssh connection: each command starts at once
s() { ssh -F "$CFG" -o LogLevel=ERROR -o ControlMaster=auto -o ControlPath="$CTL" -o ControlPersist=120 qnxvm "$@"; }

# ---------------------------------------------------------------- preparation (not part of the recording)
echo "Preparing the QNX $ARCH guest..."
if ! s true 2>/dev/null; then
  echo "  booting it (about 15 s)"
  (cd "$SMOKE" && TAKT_VM_DIR=$VM TAKT_SSH_CONFIG=$CFG TAKT_SSH_PORT=$PORT TAKT_BRIDGE_PORT=$BR ./run-vm.sh "$ARCH" >/dev/null 2>&1) \
    || { echo "  the guest did not come up; serial log: $VM/output/qemu.out"; exit 1; }
fi
for f in "$R/qnx/build/$ARCH"/*; do [ -f "$f" ] || { echo "  no qcc build in qnx/build/$ARCH (make ARCH=$ARCH)"; exit 1; }; done
s "mkdir -p $G; cd $G 2>/dev/null && [ -x ./guest.sh ] && ./guest.sh stop >/dev/null 2>&1; slay -f takt-mgr plc-sim takt-bridge takt-faults >/dev/null 2>&1; true"
scp -q -F "$CFG" -o LogLevel=ERROR "$R/qnx/build/$ARCH"/* "$R/qnx/scripts/guest.sh" "qnxvm:$G/" || { echo "  copy failed"; exit 1; }
for f in "$R/qnx/build/$ARCH"/*; do
  [ "$(wc -c < "$f" | tr -d ' ')" = "$(s "wc -c < $G/$(basename "$f")" | tr -d ' ')" ] || { echo "  copy mismatch: $(basename "$f")"; exit 1; }
done
s "chmod +x $G/*"
echo "  guest ready, current build copied and checked."

# large, readable text: in macOS Terminal set the tab's font size and a 104x30 window; restored at the end
OLDFS=""
if [ "${TERM_PROGRAM:-}" = "Apple_Terminal" ]; then
  # (the first time, macOS may ask to let Terminal control Terminal: that prompt comes now, before recording)
  OLDFS=$(osascript -e 'with timeout of 20 seconds' -e 'tell application "Terminal" to get font size of selected tab of front window' -e 'end timeout' 2>/dev/null)
  case "$OLDFS" in ''|*[!0-9.]*) OLDFS="" ;; esac   # not allowed or not a number: leave the font alone
fi
restore() { [ -n "$OLDFS" ] && osascript -e "tell application \"Terminal\" to set font size of selected tab of front window to $OLDFS" >/dev/null 2>&1; }
trap 'restore; printf "\033[0m\n"; exit 130' INT
if [ -n "$OLDFS" ]; then
  osascript -e 'tell application "Terminal" to set font size of selected tab of front window to 20' >/dev/null 2>&1
else
  echo "  (font unchanged: press Cmd+= a few times in your terminal for larger text)"
fi
printf '\033[8;30;104t'
if [ "$WAIT" = 1 ]; then
  echo; echo "Start the screen recording now, then press Enter. (Ctrl+C cancels.)"; read -r _
fi

# ---------------------------------------------------------------- the recording
TEAL=$'\033[38;5;36m'; GREY=$'\033[38;5;245m'; BOLD=$'\033[1m'; GREEN=$'\033[1;38;5;35m'; RED=$'\033[1;31m'; OFF=$'\033[0m'
type_cmd() {   # show a prompt and type the command visibly, then return
  printf '%s' "${TEAL}${BOLD}qnx#${OFF} "
  local c="$1" i
  for ((i = 0; i < ${#c}; i++)); do printf '%s' "${c:i:1}"; sleep 0.014; done
  printf '\n'; sleep 0.2
}
note() { printf '\n%s\n' "${GREY}# $*${OFF}"; sleep 0.4; }
note2() { printf '%s\n' "${GREY}# $*${OFF}"; sleep 0.4; }
run() { type_cmd "$1"; s "cd $G && $1"; }   # what is typed is exactly what runs on the guest

T0=$SECONDS
clear
printf '%s\n' "${BOLD}Takt on QNX 8.0${OFF}  ${GREY}live on a QEMU $ARCH guest${OFF}"
sleep 1

note "1. The QNX guest, and Takt's resource manager /dev/takt"
run "uname -sr"
run "./guest.sh start -I"
run "head -3 /dev/takt"
sleep 1

note "2. A short fault run: freeze, crash, garbage, lying checker, dropped link"
note2 "   a trial passes only if the PLC saw nothing unsafe and the record matches"
type_cmd "./guest.sh faults protected 8 $SEED 1 | grep -E 'takt-faults|records=|trials:'"
FO=$(s "cd $G && ./guest.sh faults protected 8 $SEED 1 2>&1")
printf '%s\n' "$FO" | grep -E 'takt-faults|records=|trials:'
run "grep -o '\"fault\":\"[a-z]*\"' faults/protected_s$SEED.jsonl | sort | uniq -c"
sleep 1.2

note "3. The on-guest test suites"
type_cmd "./guest.sh unit | grep passed"
UO=$(s "cd $G && ./guest.sh unit 2>&1"); UR=$?
printf '%s\n' "$UO" | grep "passed"
type_cmd "./guest.sh start > /dev/null; ./guest.sh integration | tail -4"
IO=$(s "cd $G && ./guest.sh start > /dev/null 2>&1; ./guest.sh integration 2>&1"); IR=$?
printf '%s\n' "$IO" | tail -4
s "cd $G && ./guest.sh stop" >/dev/null 2>&1

P=$(printf '%s\n%s\n' "$UO" "$IO" | sed -n 's/.*: \([0-9]*\) passed, \([0-9]*\) failed.*/\1/p' | awk '{t+=$1} END{print t+0}')
F=$(printf '%s\n%s\n' "$UO" "$IO" | sed -n 's/.*: \([0-9]*\) passed, \([0-9]*\) failed.*/\2/p' | awk '{t+=$1} END{print t+0}')
FT=$(printf '%s\n' "$FO" | sed -n 's/^trials: \([0-9]*\) .*/\1/p'); FF=$(printf '%s\n' "$FO" | sed -n 's/.*fail lines: \([0-9]*\).*/\1/p')
echo
if [ "$UR" = 0 ] && [ "$IR" = 0 ] && [ "$F" = 0 ] && [ "${FF:-1}" = 0 ]; then
  printf '%s\n' "${GREEN}PASS${OFF}  ${BOLD}fault run ${FT}/${FT} trials passed · unit + integration ${P} passed, 0 failed${OFF}"
else
  printf '%s\n' "${RED}FAIL${OFF}  fault run ${FF:-?} failed of ${FT:-?} · unit + integration ${P} passed, ${F} failed"
fi
sleep 2.5
restore
s -O exit >/dev/null 2>&1
[ "$WAIT" = 0 ] && echo "(recorded part: $((SECONDS - T0)) s)" >&2
exit 0
