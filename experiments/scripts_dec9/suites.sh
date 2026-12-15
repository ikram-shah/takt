#!/bin/bash
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
# suites.sh <tag>: full test suite (run_on_vm.sh) on both plain guests in parallel; detached-safe.
# Results: runs/dec9/<tag>_suite_<arch>.txt; summary line appended to runs/dec9/suites.log
R=$HOME/Desktop/ws/qnx/takt; S=$HOME/Desktop/ws/qnx/smoke; T=${1:?tag}
cd $R; mkdir -p runs/dec9
run() { # arch cfg bridgeport
  TAKT_SSH_CONFIG=$2 TAKT_BRIDGE_PORT=$3 nice -n 5 qnx/scripts/run_on_vm.sh $1 > runs/dec9/${T}_suite_$1.txt 2>&1
  echo "$(date -u +%FT%TZ) $T $1: $(grep -c '^PASS' runs/dec9/${T}_suite_$1.txt) PASS, $(grep -c '^FAIL' runs/dec9/${T}_suite_$1.txt) FAIL; $(grep 'exit codes' runs/dec9/${T}_suite_$1.txt)" >> runs/dec9/suites.log
}
run x86_64 $S/ssh/config-x86 7071 &
run aarch64le $S/ssh/config 7070 &
wait
