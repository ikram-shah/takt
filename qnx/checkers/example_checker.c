/* example_checker.c — minimal checker plugin (build as a shared object). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 * Score = mean over the whole window of feature 0, clamped to [0, 1].
 * Template for dropping in the learned checker model: replace score(). */
#include "takt_checker.h"

static float score(void *ctx, uint32_t segment, const takt_window_t *w) {
    (void)ctx; (void)segment;
    float sum = 0.0f;
    for (uint32_t f = 0; f < w->n_frames; f++) sum += w->x[(unsigned long)f * w->n_features];
    float m = sum / (float)w->n_frames;
    return m < 0.0f ? 0.0f : (m > 1.0f ? 1.0f : m);
}

static const takt_checker_t desc = {TAKT_CHECKER_ABI, "example_mean", 0, score};

const takt_checker_t *takt_checker_entry(void) { return &desc; }
