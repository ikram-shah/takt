#!/bin/bash
# judge.sh — run Takt's judge scenarios on QNX 8.0, built from source with YOUR QNX SDP.
#
#   ./judge.sh                  both guests (x86_64 and aarch64le)
#   ARCHES=x86_64 ./judge.sh    one guest
#   STAGE=smoke ./judge.sh      build, image, boot, start Takt, `cat /dev/takt`; no scenarios (plumbing check)
#
# For each architecture it:
#   1. builds takt-mgr, plc-sim and tools/vectors_client.c with qcc from your SDP;
#   2. builds QNX's own QEMU image with mkqnximage from your SDP, in runs/judge/<arch>/ (never shipped: the QNX
#      licence does not allow handing out copies, so each judge builds their own; it is deleted at the end unless
#      KEEP=1);
#   3. boots it in QEMU, copies takt-mgr, plc-sim, vectors-client and scenarios.json, starts plc-sim and takt-mgr
#      with takt-mgr's own start-up defaults;
#   4. replays judge-app/public/vectors/scenarios.json over devctl against /dev/takt and prints one PASS/FAIL line
#      per scenario, then "N/M scenarios match on QNX 8.0 (<arch>)".
# Pass/fail only: no timing is measured or printed.
#
# Needs: QNX SDP 8.0 (qcc, mkqnximage), qemu-system-x86_64 / qemu-system-aarch64, ssh, scp, ssh-keygen, python3.
#   TAKT_SDP_ENV   the SDP's qnxsdp-env.sh (default ~/qnx800/qnxsdp-env.sh)
#   TAKT_SDP_EXEC  run SDP tools through this prefix, e.g. "docker exec qnx-build" (the SDP host tools are x86_64
#                  Linux only: on Apple Silicon they run in a container); unset = run them here
#   TAKT_SDP_MAP   "host_prefix:container_prefix" when the container sees this folder at another path,
#                  e.g. "<your path>:/home/<you>"
#   TAKT_SDP_ENV_IN  qnxsdp-env.sh as the container sees it (default: TAKT_SDP_ENV mapped, else ~/qnx800/...)
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
set -uo pipefail
ROOT=$(cd "$(dirname "$0")" && pwd)
cd "$ROOT"
ARCHES=${ARCHES:-"x86_64 aarch64le"}
STAGE=${STAGE:-all}
SCEN=${SCENARIOS:-judge-app/public/vectors/scenarios.json}
SDP_ENV=${TAKT_SDP_ENV:-$HOME/qnx800/qnxsdp-env.sh}
WORKROOT=$ROOT/runs/judge
G=/data/takt-judge

map() {   # host path -> path the SDP tools see
    local p=$1
    if [ -n "${TAKT_SDP_MAP:-}" ]; then local h=${TAKT_SDP_MAP%%:*} c=${TAKT_SDP_MAP#*:}; p=${p/#$h/$c}; fi
    echo "$p"
}
sdp() {   # sdp <dir> <command...>: run in the SDP environment, in <dir>
    local dir=$1; shift
    if [ -n "${TAKT_SDP_EXEC:-}" ]; then
        local env_in=${TAKT_SDP_ENV_IN:-$(map "$SDP_ENV")}
        $TAKT_SDP_EXEC bash -c "source '$env_in' >/dev/null && cd '$(map "$dir")' && $*"
    else
        bash -c "source '$SDP_ENV' >/dev/null && cd '$dir' && $*"
    fi
}
die() { echo "judge.sh: $*" >&2; exit 1; }

[ -n "${TAKT_SDP_EXEC:-}" ] || [ -f "$SDP_ENV" ] || die "no QNX SDP environment at $SDP_ENV (set TAKT_SDP_ENV)"
for t in ssh scp ssh-keygen python3; do command -v $t >/dev/null || die "$t not found"; done
if [ "$STAGE" != smoke ]; then
    [ -f "$SCEN" ] || die "missing $SCEN"
    [ -f tools/vectors_client.c ] || die "missing tools/vectors_client.c"
fi

run_arch() {
    local arch=$1 sshp brp qemu
    case $arch in
        x86_64)    sshp=2290; brp=7190; qemu=qemu-system-x86_64 ;;
        aarch64le) sshp=2291; brp=7191; qemu=qemu-system-aarch64 ;;
        *) die "unknown arch $arch" ;;
    esac
    command -v $qemu >/dev/null || die "$qemu not found"
    local W=$WORKROOT/$arch
    rm -rf "$W"; mkdir -p "$W/vm" "$W/bin"
    echo "## $arch: build (qcc from your SDP)"
    sdp "$ROOT/qnx" make ARCH=$arch build/$arch/takt-mgr build/$arch/plc-sim build/$arch/libtakt_score_checker.so >"$W/build.log" 2>&1 \
        || { tail -20 "$W/build.log"; die "$arch: build failed"; }
    cp "qnx/build/$arch/takt-mgr" "qnx/build/$arch/plc-sim" "qnx/build/$arch/libtakt_score_checker.so" "$W/bin/"
    if [ "$STAGE" != smoke ]; then
        sdp "$ROOT" qcc -Vgcc_nto$arch -std=gnu11 -O2 -Wall -Wextra -Werror -Iqnx/include -Iqnx/src \
            -o "$(map "$W/bin/vectors-client")" tools/vectors_client.c -lm >>"$W/build.log" 2>&1 \
            || { tail -20 "$W/build.log"; die "$arch: vectors_client build failed"; }
        cp "$SCEN" "$W/bin/scenarios.json"
    fi
    echo "## $arch: image (mkqnximage from your SDP; local only, deleted at the end unless KEEP=1)"
    ssh-keygen -q -t ed25519 -N '' -f "$W/id" -C takt-judge
    sdp "$W/vm" "LC_ALL=C mkqnximage --type=qemu --arch=$arch --hostname=taktjudge --ssh-ident=$(map "$W/id.pub") --build" \
        >"$W/image.log" 2>&1 || { tail -20 "$W/image.log"; die "$arch: mkqnximage failed"; }
    [ -f "$W/vm/output/ifs.bin" ] || die "$arch: no output/ifs.bin"
    echo "## $arch: boot"
    local NET="user,id=net0,hostfwd=tcp:127.0.0.1:$sshp-:22,hostfwd=tcp:127.0.0.1:$brp-:7070" ARGS
    if [ $arch = x86_64 ]; then
        ARGS=(-smp 2 -cpu max -m 1G -drive file=output/disk-qemu.vmdk,if=ide,id=drv0
              -netdev "$NET" -device virtio-net-pci,netdev=net0
              -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0)
    else
        ARGS=(-machine virt-5.2 -cpu cortex-a57 -smp 2 -m 1G
              -drive file=output/disk-qemu.vmdk,if=none,id=drv0 -device virtio-blk-device,drive=drv0
              -netdev "$NET" -device virtio-net-device,netdev=net0
              -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-device,rng=rng0)
    fi
    (cd "$W/vm" && $qemu "${ARGS[@]}" -display none -kernel output/ifs.bin -serial file:serial.log \
        -pidfile qemu.pid -daemonize) || die "$arch: qemu failed"
    q() { ssh -p $sshp -i "$W/id" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR \
              -o ConnectTimeout=10 root@127.0.0.1 "$@"; }
    local up=0
    for _ in $(seq 1 60); do q true 2>/dev/null && { up=1; break; }; sleep 5; done
    [ $up = 1 ] || { stop_vm "$W"; die "$arch: guest did not come up (see $W/vm/serial.log)"; }
    echo "# guest: $(q uname -sm)"
    q "mkdir -p $G && rm -f $G/*" && \
    scp -q -P $sshp -i "$W/id" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR \
        "$W"/bin/* root@127.0.0.1:$G/ || { stop_vm "$W"; die "$arch: copy failed"; }
    # takt-mgr's own start-up defaults (no threshold, lease or tick flags), with the replayed-score checker plugin
    # (qnx/checkers/score_checker.c) so the scenarios' scores go through takt-mgr's checker call and thresholds
    q "cd $G && chmod 755 * && (./plc-sim > plc.log 2>&1 &) && sleep 1 && (./takt-mgr -c $G/libtakt_score_checker.so > mgr.log 2>&1 &) && sleep 1 && cat /dev/takt" \
        > "$W/start.txt" 2>&1
    grep -q '^state=IDLE' "$W/start.txt" || { cat "$W/start.txt"; stop_vm "$W"; die "$arch: takt-mgr did not start"; }
    if [ "$STAGE" = smoke ]; then
        grep -E '^state=|^checker=' "$W/start.txt"
        echo "SMOKE $arch: takt-mgr serves /dev/takt on QNX 8.0"
    else
        q "cd $G && ./vectors-client scenarios.json" > "$W/vectors.txt" 2>&1
        grep -E '^(PASS|FAIL) |^   t=|MISMATCH' "$W/vectors.txt"
        local n_pass n_all
        n_pass=$(grep -c '^PASS ' "$W/vectors.txt"); n_all=$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(len(d["scenarios"] if isinstance(d, dict) else d))' "$SCEN")
        echo "$n_pass/$n_all scenarios match on QNX 8.0 ($arch)"
    fi
    stop_vm "$W"
}
stop_vm() {
    local W=$1
    [ -f "$W/vm/qemu.pid" ] && kill "$(cat "$W/vm/qemu.pid")" 2>/dev/null
    sleep 1
    [ "${KEEP:-0}" = 1 ] || rm -rf "$W/vm"   # no copy of the QNX image is left behind
}

for a in $ARCHES; do run_arch "$a"; done
