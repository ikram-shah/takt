/* hsr_logreg_checker.c — a checker plugin that evaluates an exported logistic-regression checker: median imputation,
 * standardisation, a linear score and a logistic. Built for the frozen HSR checker (config d8ae9b7784b7362b, exported by
 * tools/export_hsr_checker.py from the VALIDATION batch b06_real_v3). The parameters are not in the repo (no weights
 * are committed): init() reads them from the file named by `config`:
 *   line 1: n (number of features)
 *   line 2..5: n medians, n means, n scales, n coefficients (whitespace separated)
 *   line 6: the intercept
 * The model gives p = P(the step failed); the plugin returns score = 1 - p, the confidence that the step worked
 * (takt_checker.h). One frame of n features per call. No training happens here.
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "takt_checker.h"

typedef struct {
    uint32_t n;
    float *med, *mean, *scale, *w, b;
} hsr_lr_t;

static int read_vec(FILE *f, float *v, uint32_t n) {
    for (uint32_t i = 0; i < n; i++) {
        double d;
        if (fscanf(f, "%lf", &d) != 1) return -1;
        v[i] = (float)d;
    }
    return 0;
}

static int hsr_init(void **ctx, const char *config) {
    if (!config) return -1;
    FILE *f = fopen(config, "r");
    if (!f) return -1;
    hsr_lr_t *m = calloc(1, sizeof *m);
    unsigned n = 0;
    int ok = m && fscanf(f, "%u", &n) == 1 && n > 0 && n < 100000;
    if (ok) {
        m->n = n;
        m->med = malloc(n * sizeof(float)); m->mean = malloc(n * sizeof(float));
        m->scale = malloc(n * sizeof(float)); m->w = malloc(n * sizeof(float));
        double b = 0;
        ok = m->med && m->mean && m->scale && m->w && !read_vec(f, m->med, n) && !read_vec(f, m->mean, n) &&
             !read_vec(f, m->scale, n) && !read_vec(f, m->w, n) && fscanf(f, "%lf", &b) == 1;
        m->b = (float)b;
    }
    fclose(f);
    if (!ok) { if (m) { free(m->med); free(m->mean); free(m->scale); free(m->w); free(m); } return -1; }
    *ctx = m;
    return 0;
}

/* p_fail in float32, the same steps tools/export_hsr_checker.py checked against the stored validation scores */
float takt_hsr_p_fail(const void *ctx, const float *x, uint32_t n);
float takt_hsr_p_fail(const void *ctx, const float *x, uint32_t n) {
    const hsr_lr_t *m = ctx;
    if (!m || n != m->n) return NAN;
    float t = m->b;
    for (uint32_t i = 0; i < n; i++) {
        float v = isnan(x[i]) ? m->med[i] : x[i];
        t += ((v - m->mean[i]) / m->scale[i]) * m->w[i];
    }
    return 1.0f / (1.0f + expf(-t));
}

static float hsr_score(void *ctx, uint32_t segment, const takt_window_t *w) {
    (void)segment;
    if (!w || w->n_frames < 1) return NAN;
    float p = takt_hsr_p_fail(ctx, w->x + (size_t)(w->n_frames - 1) * w->n_features, w->n_features);
    return p == p ? 1.0f - p : NAN;   /* NaN: no evidence */
}

static const takt_checker_t hsr_checker = {TAKT_CHECKER_ABI, "hsr_logreg_d8ae9b77", hsr_init, hsr_score};

const takt_checker_t *takt_checker_entry(void);
const takt_checker_t *takt_checker_entry(void) { return &hsr_checker; }
