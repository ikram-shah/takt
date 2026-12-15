/* takt_gbm_checker.c — learned segment checker (Goal 02): gradient-boosted trees over window statistics.
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 *
 * Window contract (see experiments/goal02_result.md): n_frames x 16 floats per frame, oldest first:
 *   0-2 force x,y,z [N] | 3-5 torque x,y,z [Nm] | 6 gripper width (sum of both fingers) [m]
 *   7 |joint velocity| [rad/s] | 8-14 joint efforts 1..7 [Nm] | 15 elapsed time [s]
 * The frames are the segment resampled to a fixed grid (128 for model R9, 64 for R14).
 *
 * Config (-C): "model=<path>;verbs=<v0>,<v1>,..."  where verbs[segment] is pick|insert|remove|place|other.
 * Score = 1 - P(fail); NaN or a bad window returns 0 (FAILED, fail-safe).
 *
 * Model file (written by experiments/goal02/export_gbm.py), little-endian:
 *   "TKGB" u32 version(1) u32 n_features u32 n_trees f64 baseline
 *   per tree: u32 n_nodes, then n_nodes x { i32 feature, f64 threshold, i32 left, i32 right, u8 is_leaf, f64 value }
 *   A sample goes left when x <= threshold (scikit-learn HistGradientBoosting, no missing values).
 */
#include "takt_checker.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NF_FRAME 16
#define N_SERIES 17
#define N_STATS 7
#define N_VERBS 4
#define MAX_SEG 64

typedef struct { int32_t f; double thr; int32_t l, r; uint8_t leaf; double v; } node_t;
typedef struct {
    uint32_t n_feat, n_trees;
    double base;
    uint32_t *tree_off;   /* first node index of each tree */
    node_t *nodes;
    int verb[MAX_SEG];    /* -1 = other, 0..3 = pick, insert, remove, place */
    uint32_t n_seg;
} gbm_t;

static const char *VERB_NAMES[N_VERBS] = {"pick", "insert", "remove", "place"};

static int rd(FILE *fp, void *p, size_t n) { return fread(p, 1, n, fp) == n ? 0 : -1; }

int gbm_load(gbm_t *g, const char *path) {
    FILE *fp = fopen(path, "rb");
    if (!fp) return -1;
    char magic[4]; uint32_t ver = 0;
    if (rd(fp, magic, 4) || memcmp(magic, "TKGB", 4) || rd(fp, &ver, 4) || ver != 1 ||
        rd(fp, &g->n_feat, 4) || rd(fp, &g->n_trees, 4) || rd(fp, &g->base, 8)) { fclose(fp); return -1; }
    size_t cap = 4096, n = 0;
    g->nodes = malloc(cap * sizeof(node_t));
    g->tree_off = malloc((g->n_trees + 1) * sizeof(uint32_t));
    if (!g->nodes || !g->tree_off) { fclose(fp); return -1; }
    for (uint32_t t = 0; t < g->n_trees; t++) {
        uint32_t nn;
        if (rd(fp, &nn, 4)) { fclose(fp); return -1; }
        g->tree_off[t] = (uint32_t)n;
        if (n + nn > cap) {
            while (n + nn > cap) cap *= 2;
            node_t *p = realloc(g->nodes, cap * sizeof(node_t));
            if (!p) { fclose(fp); return -1; }
            g->nodes = p;
        }
        for (uint32_t i = 0; i < nn; i++) {
            node_t *d = &g->nodes[n + i];
            if (rd(fp, &d->f, 4) || rd(fp, &d->thr, 8) || rd(fp, &d->l, 4) || rd(fp, &d->r, 4) ||
                rd(fp, &d->leaf, 1) || rd(fp, &d->v, 8)) { fclose(fp); return -1; }
            if (!d->leaf && (d->f < 0 || (uint32_t)d->f >= g->n_feat || d->l < 0 || d->r < 0 ||
                             (uint32_t)d->l >= nn || (uint32_t)d->r >= nn)) { fclose(fp); return -1; }
        }
        n += nn;
    }
    g->tree_off[g->n_trees] = (uint32_t)n;
    fclose(fp);
    return 0;
}

/* features, in training order: per series [max,min,mean,std,first,last,max|diff|], then verb one-hot, then duration */
static int features(const takt_window_t *w, int verb, double *x, uint32_t n_feat) {
    if (w->n_features != NF_FRAME || w->n_frames < 2) return -1;
    const uint32_t T = w->n_frames;
    if (n_feat != N_SERIES * N_STATS + N_VERBS + 1 && n_feat != N_SERIES * N_STATS + N_VERBS) return -1;
    static const int axis_order[6] = {0, 3, 1, 4, 2, 5};  /* F0,T0,F1,T1,F2,T2 */
    uint32_t k = 0;
    for (int s = 0; s < N_SERIES; s++) {
        double mx = -INFINITY, mn = INFINITY, sum = 0, sq = 0, dmax = 0, prev = 0, first = 0, last = 0;
        for (uint32_t f = 0; f < T; f++) {
            const float *fr = &w->x[(size_t)f * NF_FRAME];
            double v;
            if (s < 6) v = fr[axis_order[s]];
            else if (s == 6) v = sqrt((double)fr[0] * fr[0] + (double)fr[1] * fr[1] + (double)fr[2] * fr[2]);
            else if (s == 7) v = sqrt((double)fr[3] * fr[3] + (double)fr[4] * fr[4] + (double)fr[5] * fr[5]);
            else if (s == 8) v = fr[6];
            else if (s == 9) v = fr[7];
            else v = fr[8 + (s - 10)];
            if (!isfinite(v)) return -1;
            if (v > mx) mx = v;
            if (v < mn) mn = v;
            sum += v;
            if (f == 0) first = v;
            else { double d = fabs(v - prev); if (d > dmax) dmax = d; }
            prev = v; last = v;
        }
        double mean = sum / T;
        for (uint32_t f = 0; f < T; f++) {  /* second pass for a stable population std */
            const float *fr = &w->x[(size_t)f * NF_FRAME];
            double v;
            if (s < 6) v = fr[axis_order[s]];
            else if (s == 6) v = sqrt((double)fr[0] * fr[0] + (double)fr[1] * fr[1] + (double)fr[2] * fr[2]);
            else if (s == 7) v = sqrt((double)fr[3] * fr[3] + (double)fr[4] * fr[4] + (double)fr[5] * fr[5]);
            else if (s == 8) v = fr[6];
            else if (s == 9) v = fr[7];
            else v = fr[8 + (s - 10)];
            sq += (v - mean) * (v - mean);
        }
        x[k++] = mx; x[k++] = mn; x[k++] = mean; x[k++] = sqrt(sq / T); x[k++] = first; x[k++] = last; x[k++] = dmax;
    }
    for (int v = 0; v < N_VERBS; v++) x[k++] = (verb == v) ? 1.0 : 0.0;
    if (k < n_feat) x[k++] = (double)w->x[(size_t)(T - 1) * NF_FRAME + 15] - (double)w->x[15];
    return 0;
}

double gbm_p_fail(const gbm_t *g, const takt_window_t *w, int verb) {
    double x[N_SERIES * N_STATS + N_VERBS + 1];
    if (features(w, verb, x, g->n_feat)) return NAN;
    double raw = g->base;
    for (uint32_t t = 0; t < g->n_trees; t++) {
        const node_t *nd = &g->nodes[g->tree_off[t]];
        uint32_t i = 0;
        while (!nd[i].leaf) i = (uint32_t)(x[nd[i].f] <= nd[i].thr ? nd[i].l : nd[i].r);
        raw += nd[i].v;
    }
    return 1.0 / (1.0 + exp(-raw));
}

static int init(void **ctx, const char *config) {
    gbm_t *g = calloc(1, sizeof(gbm_t));
    if (!g || !config) { free(g); return -1; }
    for (int i = 0; i < MAX_SEG; i++) g->verb[i] = -1;
    char buf[1024], path[512] = "";
    strncpy(buf, config, sizeof(buf) - 1); buf[sizeof(buf) - 1] = 0;
    for (char *tok = strtok(buf, ";"); tok; tok = strtok(NULL, ";")) {
        if (!strncmp(tok, "model=", 6)) { strncpy(path, tok + 6, sizeof(path) - 1); path[sizeof(path) - 1] = 0; }
        else if (!strncmp(tok, "verbs=", 6)) {
            char *p = tok + 6;
            while (*p && g->n_seg < MAX_SEG) {
                char *c = strchr(p, ','); size_t len = c ? (size_t)(c - p) : strlen(p);
                int v = -1;
                for (int j = 0; j < N_VERBS; j++) if (strlen(VERB_NAMES[j]) == len && !strncmp(p, VERB_NAMES[j], len)) v = j;
                g->verb[g->n_seg++] = v;
                if (!c) break;
                p = c + 1;
            }
        }
    }
    if (!path[0] || gbm_load(g, path)) { free(g->nodes); free(g->tree_off); free(g); return -1; }
    *ctx = g;
    return 0;
}

static float score(void *ctx, uint32_t segment, const takt_window_t *w) {
    const gbm_t *g = ctx;
    if (!g || !w || !w->x) return 0.0f;
    int verb = segment < g->n_seg ? g->verb[segment] : -1;
    double p = gbm_p_fail(g, w, verb);
    if (!isfinite(p)) return 0.0f;
    return (float)(1.0 - p);
}

static const takt_checker_t desc = {TAKT_CHECKER_ABI, "goal02_gbm", init, score};

const takt_checker_t *takt_checker_entry(void) { return &desc; }

#ifdef TAKT_GBM_PARITY_MAIN
#include <time.h>
/* parity test: parity <model> <windows.bin> <expected.bin>
 * windows.bin: u32 n, u32 T, then per window i32 verb + T*16 f32 ; expected.bin: n x f64 P(fail) from Python */
int main(int argc, char **argv) {
    if (argc != 4) { fprintf(stderr, "usage: %s model windows.bin expected.bin\n", argv[0]); return 2; }
    gbm_t g = {0};
    if (gbm_load(&g, argv[1])) { fprintf(stderr, "model load failed\n"); return 1; }
    FILE *fw = fopen(argv[2], "rb"), *fe = fopen(argv[3], "rb");
    if (!fw || !fe) { fprintf(stderr, "open failed\n"); return 1; }
    uint32_t n, T;
    if (rd(fw, &n, 4) || rd(fw, &T, 4)) return 1;
    float *buf = malloc((size_t)T * NF_FRAME * sizeof(float));
    double maxd = 0, tsum = 0; uint32_t over = 0;
    for (uint32_t i = 0; i < n; i++) {
        int32_t verb; double exp_p;
        if (rd(fw, &verb, 4) || rd(fw, buf, (size_t)T * NF_FRAME * 4) || rd(fe, &exp_p, 8)) { fprintf(stderr, "short read\n"); return 1; }
        takt_window_t w = {T, NF_FRAME, buf};
        struct timespec t0, t1;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        double p = 0;
        for (int r = 0; r < 100; r++) p = gbm_p_fail(&g, &w, verb);   /* time 100 checks of this window */
        clock_gettime(CLOCK_MONOTONIC, &t1);
        tsum += (t1.tv_sec - t0.tv_sec) * 1e6 + (t1.tv_nsec - t0.tv_nsec) / 1e3;
        double d = fabs(p - exp_p);
        if (!(d <= maxd)) maxd = d;
        if (!(d <= 1e-4)) over++;
    }
    printf("parity n=%u T=%u max_abs_diff=%.3g n_over_1e-4=%u mean_check_us=%.2f\n", n, T, maxd, over, tsum / (100.0 * n));
    return over ? 1 : 0;
}
#endif
