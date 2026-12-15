/* wasm/unity.c — the browser core as one translation unit, so the wasm32 object needs no cross-object linking
 * (wasm/link.py turns that one object into a module). It only includes the real sources, unchanged.
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#include "../qnx/src/takt_core.c"
#include "../qnx/src/takt_chain.c"
#include "../qnx/src/takt_checker.c"
#include "../qnx/checkers/score_checker.c"
#include "wasm_api.c"
#include "libc_min.c"
