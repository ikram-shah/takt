#!/bin/bash
# wasm/build.sh — build Takt's decision core for the browser judge app.
#   wasm/build.sh [out_dir]        default out_dir: judge-app/public/core
# Compiles the SAME sources takt-mgr links (qnx/src/takt_core.c, qnx/src/takt_checker.c, and the replayed-score
# checker qnx/checkers/score_checker.c that judge.sh loads into takt-mgr as a plugin) plus wasm/wasm_api.c (argument
# translation only; implements judge-app/abi/takt_wasm.h) and wasm/libc_min.c. No QNX headers, no clock.
# They are compiled as one translation unit (wasm/unity.c only #includes them) with Apple clang's wasm32 target, and
# wasm/link.py turns that one object into a module (Apple clang has no wasm-ld; see link.py). With wasm-ld on PATH
# (WASM_LD=1) it links with wasm-ld instead.
# Writes <out_dir>/takt_core.wasm and <out_dir>/BUILD.json {"commit", "sources", "sha256"}.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
OUT=${1:-judge-app/public/core}
ABI=judge-app/abi
SOURCES=(qnx/src/takt_core.c qnx/src/takt_chain.c qnx/src/takt_checker.c qnx/checkers/score_checker.c wasm/wasm_api.c wasm/libc_min.c)
HEADERS=(qnx/src/takt_core.h qnx/src/takt_chain.h qnx/include/takt_proto.h qnx/include/takt_checker.h wasm/include/errno.h
         wasm/include/string.h "$ABI/takt_wasm.h")
TOOLS=(wasm/unity.c wasm/link.py wasm/build.sh)
for f in "${SOURCES[@]}" "${HEADERS[@]}" "${TOOLS[@]}"; do [ -f "$f" ] || { echo "build.sh: missing $f" >&2; exit 1; }; done
mkdir -p "$OUT"
FLAGS=(--target=wasm32 -nostdlib -ffreestanding -fno-builtin -O2 -Wall -Wextra -Werror -fvisibility=hidden
       -Iwasm/include -Iqnx/include -Iqnx/src -I"$ABI")
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
if [ "${WASM_LD:-0}" = 1 ]; then
    clang "${FLAGS[@]}" -Wl,--no-entry -Wl,--export-dynamic -o "$OUT/takt_core.wasm" wasm/unity.c
else
    clang "${FLAGS[@]}" -c -o "$TMP/core.o" wasm/unity.c
    python3 -I wasm/link.py "$TMP/core.o" "$OUT/takt_core.wasm"
fi
SHA=$(shasum -a 256 "$OUT/takt_core.wasm" | cut -d' ' -f1)
COMMIT=$(git rev-parse HEAD)
DIRTY=$(git status --porcelain -- "${SOURCES[@]}" "${HEADERS[@]}" "${TOOLS[@]}" | wc -l | tr -d ' ')
[ "$DIRTY" = 0 ] || echo "build.sh: WARNING: sources differ from commit $COMMIT (commit first for a reproducible BUILD.json)" >&2
python3 -I - "$OUT/BUILD.json" "$COMMIT" "$SHA" "${SOURCES[@]}" "${HEADERS[@]}" "${TOOLS[@]}" <<'PY'
import json, sys
out, commit, sha, *src = sys.argv[1:]
json.dump({"commit": commit, "sources": src, "sha256": sha}, open(out, "w"), indent=2)
open(out, "a").write("\n")
PY
echo "wrote $OUT/takt_core.wasm (sha256 $SHA) and $OUT/BUILD.json"
