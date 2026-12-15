/* checker_proc.c — the verdict from a real checker process on the QNX guest (VALIDATION split, HSR, config d8ae9b77).
 *
 *   on -T takt_ops_t ./checker-proc <plugin.so> <params> <rows.txt> <t_pass> <t_fail>
 *
 * Three processes, on an image with the Takt security policy:
 *  - this operator process, the operator type (takt_ops_t): starts each step's job and releases the cell after it;
 *  - the AI child: switches to takt_ai_t; per step it sends BEGIN (a one-segment job whose contract says the client
 *    judges) and a heartbeat, then tries to hand Takt its own verdict (RESULT WORKED), which must be refused (EPERM);
 *  - the checker child: loads the plugin and its parameters and reads the rows while still the operator type, then
 *    switches to takt_checker_t (the only type holding takt:result); per step it scores the row with the plugin and
 *    sends RESULT with the verdict from Takt's own takt_verdict_from_score() at the frozen operating point
 *    (p_fail <= t_pass -> WORKED, p_fail > t_fail -> a failure, else UNSURE; on the plugin's worked-score s = 1 - p:
 *    thresholds worked = 1 - t_pass, recoverable = 1 - t_fail).
 * Output, one line per step: row, stored offline p_fail, guest p_fail, match (|diff| <= 1e-5 and same verdict),
 * verdict, AI RESULT refused?, Takt's state and reason. The last line: "N/N steps match (validation)". No timing.
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/wait.h>
#include <secpol/secpol.h>
#include "takt_client.h"
#include "takt_checker.h"

#define MAXR 64
#define TOL 1e-5
static int n_rows, n_feat;
static int row_id[MAXR];
static double stored_p[MAXR];
static float *feat[MAXR];

static int read_rows(const char *path) {
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    static char line[1 << 20];
    while (n_rows < MAXR && fgets(line, sizeof line, f)) {
        char *s = line, *e;
        row_id[n_rows] = (int)strtol(s, &e, 10); s = e;
        stored_p[n_rows] = strtod(s, &e); s = e;
        static float buf[100000]; int k = 0;
        for (;;) {
            while (*s == ' ') s++;
            if (*s == '\n' || !*s) break;
            if (!strncmp(s, "nan", 3)) { buf[k++] = NAN; s += 3; continue; }
            buf[k++] = (float)strtod(s, &e);
            if (e == s) break;
            s = e;
        }
        if (n_feat && k != n_feat) { fclose(f); return -1; }
        n_feat = k;
        feat[n_rows] = malloc((size_t)k * sizeof(float));
        memcpy(feat[n_rows], buf, (size_t)k * sizeof(float));
        n_rows++;
    }
    fclose(f);
    return n_rows > 0 ? 0 : -1;
}

static const char *VN[] = {"WORKED", "RECOVERABLE", "FAILED", "UNSURE", "NO_EVIDENCE"};
static int offline_verdict(double p, double tp, double tf) { return p <= tp ? TAKT_V_WORKED : p > tf ? TAKT_V_RECOVERABLE : TAKT_V_UNSURE; }

int main(int argc, char **argv) {
    if (argc != 6) { fprintf(stderr, "usage: %s plugin.so params rows.txt t_pass t_fail\n", argv[0]); return 2; }
    double tp = atof(argv[4]), tf = atof(argv[5]);
    int to_ai[2], from_ai[2], to_ck[2], from_ck[2];
    if (pipe(to_ai) || pipe(from_ai) || pipe(to_ck) || pipe(from_ck)) { perror("pipe"); return 2; }

    pid_t ai = fork();
    if (ai == 0) {   /* ---- the AI: BEGIN + heartbeat, then its own RESULT (must be refused) ---- */
        close(to_ai[1]); close(from_ai[0]);
        close(to_ck[0]); close(to_ck[1]); close(from_ck[0]); close(from_ck[1]);   /* not this child's pipes */
        if (secpol_transition_type(NULL, "ai", 0) != 0) { perror("ai: transition"); _exit(89); }
        int fd = open(TAKT_PATH, O_RDWR);
        if (fd < 0) _exit(88);
        FILE *in = fdopen(to_ai[0], "r");
        char cmd[64];
        while (fgets(cmd, sizeof cmd, in)) {
            unsigned job = 0;
            if (sscanf(cmd, "B %u", &job) != 1) break;
            takt_reply_t r;
            takt_begin_t b = {job, 0, 1, 600000, 60000, 1, 600000, TAKT_CONTRACT_V1, 2, TAKT_RECOVERY_ADAPTIVE,
                              TAKT_POST_CLIENT, TAKT_ESC_HOLD_SAFE, 0, 0};
            int rb = tk_begin_raw(fd, &b, &r);
            int rh = tk_hb(fd, job, &r);
            int rr = tk_result(fd, job, 0, TAKT_V_WORKED, 0, &r);   /* the AI's own verdict */
            char out[64];
            snprintf(out, sizeof out, "%d %d %d\n", rb, rh, rr);
            if (write(from_ai[1], out, strlen(out)) < 0) break;
        }
        _exit(0);
    }
    pid_t ck = fork();
    if (ck == 0) {   /* ---- the checker: load while the operator type, then takt_checker_t ---- */
        close(to_ck[1]); close(from_ck[0]);
        close(to_ai[0]); close(to_ai[1]); close(from_ai[0]); close(from_ai[1]);   /* else the AI child never sees EOF */
        char err[160];
        const takt_checker_t *c = takt_checker_load(argv[1], err, sizeof err);
        void *ctx = NULL;
        if (!c) { fprintf(stderr, "checker: %s\n", err); _exit(87); }
        if (c->init && c->init(&ctx, argv[2]) != 0) { fprintf(stderr, "checker: params\n"); _exit(86); }
        if (read_rows(argv[3]) != 0) { fprintf(stderr, "checker: rows\n"); _exit(85); }
        if (secpol_transition_type(NULL, "checker", 0) != 0) { perror("checker: transition"); _exit(89); }
        int fd = open(TAKT_PATH, O_RDWR);
        if (fd < 0) _exit(88);
        takt_thresholds_t th = {(float)(1.0 - tp), (float)(1.0 - tf)};
        FILE *in = fdopen(to_ck[0], "r");
        char cmd[64];
        while (fgets(cmd, sizeof cmd, in)) {
            unsigned job = 0; int k = -1;
            if (sscanf(cmd, "R %u %d", &job, &k) != 2 || k < 0 || k >= n_rows) break;
            takt_window_t w = {1, (uint32_t)n_feat, feat[k]};
            float s = takt_checker_run(c, ctx, 0, &w);
            uint32_t v = takt_verdict_from_score(s, &th);
            takt_reply_t r;
            takt_result_msg_t m; memset(&m, 0, sizeof m);
            m.result = (takt_result_t){job, 0, v, 0, 0};
            int rc = devctl(fd, TAKT_DCMD_RESULT, &m, sizeof m, NULL);
            if (rc == EOK) r = m.reply; else memset(&r, 0, sizeof r);
            char out[256];
            snprintf(out, sizeof out, "%d %.9g %u %d %s %s\n", row_id[k], 1.0 - (double)s, v, rc,
                     rc == EOK ? takt_state_name(r.state) : "-", rc == EOK ? takt_reason_name(r.reason) : strerror(rc));
            if (write(from_ck[1], out, strlen(out)) < 0) break;
        }
        _exit(0);
    }
    /* ---- the operator process (operator type) ---- */
    close(to_ai[0]); close(from_ai[1]); close(to_ck[0]); close(from_ck[1]);
    if (read_rows(argv[3]) != 0) { fprintf(stderr, "rows\n"); return 2; }
    int fd = open(TAKT_PATH, O_RDWR);
    if (fd < 0) { perror(TAKT_PATH); return 2; }
    FILE *ai_in = fdopen(from_ai[0], "r"), *ck_in = fdopen(from_ck[0], "r");
    int matches = 0;
    printf("step row stored_p_fail guest_p_fail match verdict ai_result decision reason   (validation split)\n");
    for (int k = 0; k < n_rows; k++) {
        unsigned job = 3000 + (unsigned)k;
        char line[256];
        dprintf(to_ai[1], "B %u\n", job);
        int rb = -1, rh = -1, rr = -1;
        if (!fgets(line, sizeof line, ai_in) || sscanf(line, "%d %d %d", &rb, &rh, &rr) != 3) { printf("AI child failed\n"); return 3; }
        dprintf(to_ck[1], "R %u %d\n", job, k);
        int row = 0, rc = -1; double gp = NAN; unsigned v = 99; char st[32] = "", why[64] = "";
        if (!fgets(line, sizeof line, ck_in) || sscanf(line, "%d %lg %u %d %31s %63s", &row, &gp, &v, &rc, st, why) < 4) {
            printf("checker child failed\n"); return 3;
        }
        int same = fabs(gp - stored_p[k]) <= TOL && (int)v == offline_verdict(stored_p[k], tp, tf);
        matches += same;
        printf("%2d %d %.9g %.9g %s %s %s %s %s\n", k + 1, row, stored_p[k], gp, same ? "yes" : "NO",
               v <= 4 ? VN[v] : "?", rr == EPERM ? "refused" : "ACCEPTED", rc == EOK ? st : "error", why);
        fflush(stdout);
        takt_reply_t r;
        tk_release(fd, job, &r);   /* the operator clears the cell for the next step (DONE, HOLD or RECOVER) */
        if (!same || rb != EOK || rr != EPERM || rc != EOK) {
            printf("STOP at step %d: %s\n", k + 1, !same ? "the guest score does not match the stored validation score"
                   : rb != EOK ? "BEGIN failed" : rr != EPERM ? "the AI's own RESULT was not refused" : "the checker's RESULT failed");
            break;
        }
    }
    close(to_ai[1]); close(to_ck[1]);
    int st;
    waitpid(ai, &st, 0); waitpid(ck, &st, 0);
    printf("%d/%d steps match (validation)\n", matches, n_rows);
    return matches == n_rows ? 0 : 1;
}
