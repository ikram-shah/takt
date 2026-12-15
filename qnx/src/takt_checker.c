/* takt_checker.c — checker plumbing + built-in baseline checker. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 * Portable (no OS calls, no libc): takt-mgr and the browser core (wasm/) both build this file. The plugin loader
 * (dlopen) is in takt_checker_load.c. */
#include <stddef.h>
#include "takt_checker.h"
#include "takt_proto.h"

/* the published rule: no score (NaN, or out of range: the checker has no usable evidence) -> NO_EVIDENCE (hold);
 * score >= commit line -> WORKED; score above the fail line -> UNSURE (hold for a person); at or below it -> a failure,
 * RECOVERABLE (retried while the step has time and retries left; the core decides that) */
uint32_t takt_verdict_from_score(float s, const takt_thresholds_t *t) {
    if (!(s >= 0.0f && s <= 1.0f)) return TAKT_V_NO_EVIDENCE;
    if (s >= t->worked) return TAKT_V_WORKED;
    if (s > t->recoverable) return TAKT_V_UNSURE;
    return TAKT_V_RECOVERABLE;
}

float takt_checker_run(const takt_checker_t *c, void *ctx, uint32_t segment, const takt_window_t *w) {
    /* no checker, no window, or a score that is not a number in [0, 1]: no evidence (NaN), which holds the step */
    if (!c || !c->score || !w || w->n_frames == 0 || w->n_features == 0 || !w->x) return __builtin_nanf("");
    float s = c->score(ctx, segment, w);
    if (!(s >= 0.0f && s <= 1.0f)) return __builtin_nanf("");
    return s;
}

static float goal_fraction(void *ctx, uint32_t segment, const takt_window_t *w) {
    (void)ctx; (void)segment;
    uint32_t k = w->n_frames < 10 ? w->n_frames : 10, hold = 0;
    for (uint32_t f = w->n_frames - k; f < w->n_frames; f++)
        if (w->x[(size_t)f * w->n_features] >= 0.5f) hold++;
    return (float)hold / (float)k;
}

static const takt_checker_t builtin = {TAKT_CHECKER_ABI, "goal_fraction", NULL, goal_fraction};

const takt_checker_t *takt_checker_builtin(void) { return &builtin; }
