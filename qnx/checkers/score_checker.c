/* score_checker.c — the "replayed score" checker: the score is the last frame's feature 0, clamped by
 * takt_checker_run() like any checker's. Used where the score was computed elsewhere and is replayed: the judge
 * scenarios (judge-app/public/vectors/scenarios.json) on QNX (built as a takt-mgr plugin, -c libtakt_score_checker.so)
 * and in the browser core (wasm/wasm_api.c links this file). Either way the verdict comes from takt-mgr's own
 * takt_verdict_from_score() with takt-mgr's thresholds; NaN (no evidence) -> NO_EVIDENCE (hold).
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#include <stddef.h>
#include "takt_checker.h"

static float replayed_score(void *ctx, uint32_t segment, const takt_window_t *w) {
    (void)ctx; (void)segment;
    return w->x[(size_t)(w->n_frames - 1) * w->n_features];
}

const takt_checker_t takt_score_checker = {TAKT_CHECKER_ABI, "replayed_score", NULL, replayed_score};

const takt_checker_t *takt_checker_entry(void);
const takt_checker_t *takt_checker_entry(void) { return &takt_score_checker; }
