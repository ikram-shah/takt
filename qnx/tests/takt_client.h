/* takt_client.h — small client helpers for /dev/takt and /dev/takt/plc (tests and demo). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#ifndef TAKT_CLIENT_H
#define TAKT_CLIENT_H

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <devctl.h>
#include "takt_proto.h"

static inline void tk_msleep(unsigned ms) {
    struct timespec ts = {ms / 1000, (long)(ms % 1000) * 1000000L};
    while (nanosleep(&ts, &ts) == -1 && errno == EINTR) {}
}

/* default action contract for the helpers: 2 attempts, adaptive rollback, the client's verdict (RESULT or CHECK),
 * escalate to HOLD_SAFE, no precondition */
#define TK_CONTRACT TAKT_CONTRACT_V1, 2, TAKT_RECOVERY_ADAPTIVE, TAKT_POST_CLIENT, TAKT_ESC_HOLD_SAFE, 0
/* BEGIN with a complete, caller-built request (contract tests) */
static inline int tk_begin_raw(int fd, const takt_begin_t *b, takt_reply_t *r) {
    takt_begin_msg_t m;
    memset(&m, 0, sizeof m);
    m.begin = *b;
    int rc = devctl(fd, TAKT_DCMD_BEGIN, &m, sizeof m, NULL);
    if (rc == EOK && r) *r = m.reply;
    return rc;
}
/* BEGIN with an explicit segment deadline */
static inline int tk_begin_d(int fd, uint32_t job, uint32_t seg, uint32_t nseg, uint32_t budget_ms, uint32_t hb_ms,
                             uint32_t pose, uint32_t deadline_ms, takt_reply_t *r) {
    takt_begin_msg_t m;
    memset(&m, 0, sizeof m);
    m.begin = (takt_begin_t){job, seg, nseg, budget_ms, hb_ms, pose, deadline_ms, TK_CONTRACT, 0};
    int rc = devctl(fd, TAKT_DCMD_BEGIN, &m, sizeof m, NULL);
    if (rc == EOK && r) *r = m.reply;
    return rc;
}
/* BEGIN whose segment deadline is the job budget (the tests that are about other limits) */
static inline int tk_begin(int fd, uint32_t job, uint32_t seg, uint32_t nseg, uint32_t budget_ms, uint32_t hb_ms,
                           uint32_t pose, takt_reply_t *r) {
    takt_begin_msg_t m;
    memset(&m, 0, sizeof m);
    m.begin = (takt_begin_t){job, seg, nseg, budget_ms, hb_ms, pose, budget_ms, TK_CONTRACT, 0};
    int rc = devctl(fd, TAKT_DCMD_BEGIN, &m, sizeof m, NULL);
    if (rc == EOK && r) *r = m.reply;
    return rc;
}

static inline int tk_result(int fd, uint32_t job, uint32_t seg, uint32_t verdict, uint32_t holds, takt_reply_t *r) {
    takt_result_msg_t m;
    memset(&m, 0, sizeof m);
    m.result = (takt_result_t){job, seg, verdict, holds, 0};
    int rc = devctl(fd, TAKT_DCMD_RESULT, &m, sizeof m, NULL);
    if (rc == EOK && r) *r = m.reply;
    return rc;
}

static inline int tk_check(int fd, uint32_t job, uint32_t seg, uint32_t holds, uint32_t n_frames,
                           uint32_t n_features, const float *x, takt_reply_t *r) {
    static union { takt_check_msg_t m; char raw[sizeof(takt_check_msg_t) + TAKT_CHECK_MAX_VALUES * 4 + 64]; } u;
    unsigned long nv = (unsigned long)n_frames * n_features;
    if (nv > TAKT_CHECK_MAX_VALUES + 16) return EINVAL;   /* allow slightly oversize to test the server check */
    memset(&u, 0, sizeof u);
    u.m.hdr = (takt_check_hdr_t){job, seg, holds, n_frames, n_features, 0};
    memcpy(u.raw + sizeof(takt_check_hdr_t), x, nv * sizeof(float));
    size_t len = sizeof(takt_check_hdr_t) + nv * sizeof(float);
    if (len < sizeof(takt_check_msg_t)) len = sizeof(takt_check_msg_t);
    int rc = devctl(fd, TAKT_DCMD_CHECK, &u, len, NULL);
    if (rc == EOK && r) *r = u.m.reply;
    return rc;
}

static inline int tk_job(int fd, int dcmd, uint32_t job, takt_reply_t *r) {
    takt_job_msg_t m;
    memset(&m, 0, sizeof m);
    m.job.job_id = job;
    int rc = devctl(fd, dcmd, &m, sizeof m, NULL);
    if (rc == EOK && r) *r = m.reply;
    return rc;
}
#define tk_hb(fd, job, r) tk_job(fd, TAKT_DCMD_HEARTBEAT, job, r)
#define tk_release(fd, job, r) tk_job(fd, TAKT_DCMD_RELEASE, job, r)

/* read a whole text file (e.g. /dev/takt) into buf; returns length or -1 */
static inline int tk_read(const char *path, char *buf, int n) {
    int fd = open(path, O_RDONLY);
    if (fd < 0) return -1;
    int have = 0;
    ssize_t k;
    while (have < n - 1 && (k = read(fd, buf + have, (size_t)(n - 1 - have))) > 0) have += (int)k;
    close(fd);
    buf[have] = 0;
    return have;
}

static inline int tk_plc(int dcmd, takt_plc_status_t *st) {
    int fd = open(TAKT_PLC_PATH, O_RDWR);
    if (fd < 0) return errno;
    int rc = devctl(fd, dcmd, st, sizeof *st, NULL);
    close(fd);
    return rc;
}

/* window with feature 0 = goal flag: the last `good` of n frames have the goal holding */
static inline void tk_window(float *x, uint32_t n, uint32_t nf, uint32_t good) {
    for (uint32_t f = 0; f < n; f++) {
        x[f * nf] = (f >= n - good) ? 1.0f : 0.0f;
        for (uint32_t j = 1; j < nf; j++) x[f * nf + j] = 0.01f * (float)(f + j);   /* filler features */
    }
}
/* report a segment's outcome the way a client must since 8a: through takt-mgr's own checker (CHECK), with a window
 * whose goal fraction gives that verdict under the default thresholds 0.8 / 0.2. The built-in checker scores the last
 * 10 frames, and tk_window puts the good frames last: 20 good -> 1.0 WORKED, 1 good -> 0.1 a failure (retried),
 * 5 good -> 0.5 unsure (held). RESULT itself is now accepted only from the checker's policy type (tk_result sends the raw RESULT). */
static inline int tk_verdict(int fd, uint32_t job, uint32_t seg, uint32_t verdict, uint32_t holds, takt_reply_t *r) {
    float x[20 * 4];
    /* 12 Dec rule: a failure (score <= 0.2) is retried, an unsure score (between the lines) holds. RECOVERABLE -> 1 good
     * (0.1); FAILED (hold) -> 5 good (0.5, unsure: a score can no longer mean "unrecoverable") */
    tk_window(x, 20, 4, verdict == TAKT_V_WORKED ? 20u : verdict == TAKT_V_RECOVERABLE ? 1u : 5u);
    return tk_check(fd, job, seg, holds, 20, 4, x, r);
}

#endif
