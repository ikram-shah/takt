/* takt_checker.h — pluggable segment checker: feature window in, score out. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 * See qnx/CHECKER_API.md. A plugin is a shared object exporting
 *     const takt_checker_t *takt_checker_entry(void);
 */
#ifndef TAKT_CHECKER_H
#define TAKT_CHECKER_H

#include <stdint.h>

#define TAKT_CHECKER_ABI 1

/* n_frames x n_features floats, row-major: x[f * n_features + j] is feature j at frame f (oldest first) */
typedef struct {
    uint32_t n_frames;
    uint32_t n_features;
    const float *x;
} takt_window_t;

typedef struct {
    uint32_t abi;            /* must be TAKT_CHECKER_ABI */
    const char *name;
    /* optional: called once at start-up, before abilities are dropped; return 0 on success */
    int (*init)(void **ctx, const char *config);
    /* required: return a score in [0, 1] = confidence that `segment` worked.
     * NaN or out-of-range means no evidence (NO_EVIDENCE: the step holds). Must not block. */
    float (*score)(void *ctx, uint32_t segment, const takt_window_t *w);
} takt_checker_t;

/* score -> verdict (12 Dec rule): no score -> NO_EVIDENCE; score >= worked -> WORKED; score > recoverable -> UNSURE;
 * else RECOVERABLE (a failure, retried while time and retries last) */
typedef struct {
    float worked;
    float recoverable;
} takt_thresholds_t;

#define TAKT_DEFAULT_THRESHOLDS {0.8f, 0.2f}

uint32_t takt_verdict_from_score(float score, const takt_thresholds_t *t);
float takt_checker_run(const takt_checker_t *c, void *ctx, uint32_t segment, const takt_window_t *w);

/* built-in baseline: feature 0 is the segment's goal flag (1 = goal holds);
 * score = fraction of the last min(n_frames, 10) frames with feature 0 >= 0.5 */
const takt_checker_t *takt_checker_builtin(void);

/* dlopen a plugin and validate it; returns NULL and fills err on failure */
const takt_checker_t *takt_checker_load(const char *path, char *err, int errlen);

#endif
