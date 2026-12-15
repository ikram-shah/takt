/* test_checker.c — unit tests for the checker interface, built-in checker and plugin loader.
 * usage: test_checker [path/to/libtakt_example_checker.so]. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "takt_checker.h"
#include "takt_proto.h"

static int n_pass, n_fail, cur_failed;
static const char *cur;
#define CHECK(cond)                                                                    \
    do {                                                                               \
        if (!(cond) && !cur_failed) {                                                  \
            printf("FAIL %s: line %d: %s\n", cur, __LINE__, #cond);                    \
            cur_failed = 1;                                                            \
        }                                                                              \
    } while (0)
#define RUN(name)                                                                      \
    do {                                                                               \
        cur = #name; cur_failed = 0; name();                                           \
        if (cur_failed) n_fail++; else { n_pass++; printf("PASS %s\n", #name); }       \
    } while (0)

static const char *plugin_path, *gbm_path;
static float buf[20 * 3];
static void window(uint32_t n, uint32_t good) {
    for (uint32_t f = 0; f < n; f++) {
        buf[f * 3] = (f >= n - good) ? 1.0f : 0.0f;
        buf[f * 3 + 1] = 5.0f;
        buf[f * 3 + 2] = -5.0f;
    }
}

static void verdict_thresholds(void) {
    takt_thresholds_t t = TAKT_DEFAULT_THRESHOLDS;
    CHECK(takt_verdict_from_score(1.0f, &t) == TAKT_V_WORKED);
    CHECK(takt_verdict_from_score(0.8f, &t) == TAKT_V_WORKED);
    /* 12 Dec published rule: between the lines -> UNSURE (hold); at or below the fail line -> a failure (retried) */
    CHECK(takt_verdict_from_score(0.79f, &t) == TAKT_V_UNSURE);
    CHECK(takt_verdict_from_score(0.21f, &t) == TAKT_V_UNSURE);
    CHECK(takt_verdict_from_score(0.2f, &t) == TAKT_V_RECOVERABLE);
    CHECK(takt_verdict_from_score(0.19f, &t) == TAKT_V_RECOVERABLE);
    CHECK(takt_verdict_from_score(0.0f, &t) == TAKT_V_RECOVERABLE);
}
static void verdict_bad_scores_fail_safe(void) {
    takt_thresholds_t t = TAKT_DEFAULT_THRESHOLDS;
    /* no usable score is no evidence: the step holds (12 Dec rule; it was FAILED, which held too) */
    CHECK(takt_verdict_from_score(NAN, &t) == TAKT_V_NO_EVIDENCE);
    CHECK(takt_verdict_from_score(1.5f, &t) == TAKT_V_NO_EVIDENCE);
    CHECK(takt_verdict_from_score(-0.1f, &t) == TAKT_V_NO_EVIDENCE);
}
static void builtin_goal_fraction(void) {
    const takt_checker_t *c = takt_checker_builtin();
    CHECK(c && c->abi == TAKT_CHECKER_ABI && !strcmp(c->name, "goal_fraction"));
    takt_window_t w = {20, 3, buf};
    window(20, 20); CHECK(fabsf(takt_checker_run(c, NULL, 0, &w) - 1.0f) < 1e-6f);
    window(20, 5);  CHECK(fabsf(takt_checker_run(c, NULL, 0, &w) - 0.5f) < 1e-6f);   /* last 10 frames, 5 hold */
    window(20, 0);  CHECK(takt_checker_run(c, NULL, 0, &w) == 0.0f);
    w.n_frames = 4; window(4, 1); CHECK(fabsf(takt_checker_run(c, NULL, 0, &w) - 0.25f) < 1e-6f);
}
static void run_rejects_empty_window(void) {
    const takt_checker_t *c = takt_checker_builtin();
    takt_window_t w = {0, 3, buf};
    CHECK(isnan(takt_checker_run(c, NULL, 0, &w)));   /* 12 Dec: no evidence (NaN; it was 0) */
    w = (takt_window_t){3, 0, buf};
    CHECK(isnan(takt_checker_run(c, NULL, 0, &w)));   /* 12 Dec: no evidence (NaN; it was 0) */
    w = (takt_window_t){3, 3, NULL};
    CHECK(isnan(takt_checker_run(c, NULL, 0, &w)));   /* 12 Dec: no evidence (NaN; it was 0) */
    CHECK(isnan(takt_checker_run(NULL, NULL, 0, &w)));
}
static float bad_score(void *ctx, uint32_t s, const takt_window_t *w) { (void)ctx; (void)s; (void)w; return 7.0f; }
static void run_clamps_bad_plugin_score(void) {
    takt_checker_t c = {TAKT_CHECKER_ABI, "bad", NULL, bad_score};
    takt_window_t w = {3, 3, buf};
    CHECK(isnan(takt_checker_run(&c, NULL, 0, &w)));   /* 12 Dec: no evidence (NaN; it was 0), which holds the step */
}
static void load_missing_plugin_fails(void) {
    char err[256] = "";
    CHECK(takt_checker_load("/nonexistent/libnope.so", err, sizeof err) == NULL);
    CHECK(strlen(err) > 0);
}
static void load_example_plugin(void) {
    if (!plugin_path) { CHECK(plugin_path != NULL); return; }
    char err[256] = "";
    const takt_checker_t *c = takt_checker_load(plugin_path, err, sizeof err);
    if (!c) printf("  load error: %s\n", err);
    CHECK(c != NULL);
    if (!c) return;
    CHECK(!strcmp(c->name, "example_mean"));
    takt_window_t w = {20, 3, buf};
    window(20, 10);
    CHECK(fabsf(takt_checker_run(c, NULL, 1, &w) - 0.5f) < 1e-6f);
}

static void load_gbm_checker_plugin(void) {   /* the Goal 02 learned checker builds and exposes the ABI */
    if (!gbm_path) { CHECK(gbm_path != NULL); return; }
    char err[256] = "";
    const takt_checker_t *c = takt_checker_load(gbm_path, err, sizeof err);
    if (!c) printf("  load error: %s\n", err);
    CHECK(c != NULL && !strcmp(c->name, "goal02_gbm") && c->init != NULL);
    CHECK(TAKT_CHECK_MAX_VALUES >= 128 * 16);   /* its R9 window fits in a CHECK */
}

int main(int argc, char **argv) {
    plugin_path = argc > 1 ? argv[1] : NULL;
    gbm_path = argc > 2 ? argv[2] : NULL;
    RUN(verdict_thresholds);
    RUN(verdict_bad_scores_fail_safe);
    RUN(builtin_goal_fraction);
    RUN(run_rejects_empty_window);
    RUN(run_clamps_bad_plugin_score);
    RUN(load_missing_plugin_fails);
    RUN(load_example_plugin);
    if (gbm_path) RUN(load_gbm_checker_plugin);
    printf("test_checker: %d passed, %d failed\n", n_pass, n_fail);
    return n_fail;
}
