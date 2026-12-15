/* vectors_client.c — replay the judge scenarios (judge-app/public/vectors/scenarios.json) against takt-mgr on QNX,
 * over devctl on /dev/takt, and print one PASS / FAIL line per scenario. Pass/fail only: no timing is printed.
 *   usage (as root, takt-mgr started with -c ./libtakt_score_checker.so, plc-sim running):
 *       vectors-client scenarios.json
 *
 * The argument translation is the same as the browser core's (wasm/wasm_api.c), stated once:
 *  - each scenario is replayed in real time from its own t = 0 (the steps' t values are ms); a fresh job id per
 *    scenario; a step is a one-segment job (BEGIN step 1 = segment 0 of 1). Contract from "config": budget = deadline
 *    = takt_ms, hb_timeout = hb_timeout_ms, attempts = retry_budget + 1, adaptive recovery, takt-mgr's plugin checker,
 *    escalate to HOLD_SAFE, no precondition.
 *  - action ids: attempt A sends BEGIN with id 2A and its result (a CHECK) with id 2A+1.
 *  - result: a CHECK with one frame, feature 0 = the score (NaN for NO_EVIDENCE), so takt-mgr's own checker call
 *    (the replayed-score plugin) and takt_verdict_from_score() with takt-mgr's thresholds decide.
 *  - evidence age: plc-sim's sensors (what takt-mgr reads for the verdict) are frozen at t - age (or at once, if that
 *    is earlier than now) and live again after the result. So the reading is at least `age` old.
 *  - liveness: the AI heartbeats every 100 ms while its job runs, except in scenarios with a "tick" step (the watchdog
 *    scenarios, where silence is the point); explicit "hb" steps are sent and checked either way.
 *  - "tick": on QNX the watchdog is takt-mgr's kernel timer pulse, so there is nothing to send: the client waits for t
 *    and reads the cell's state.
 *  - release: OPERATOR = this process (root, takt-mgr's default operator); AI = a child that drops to uid 1000.
 *  - reply: EALREADY (dev_info) -> DUPLICATE; another errno -> REFUSED (reason = the cell's current reason); else the
 *    state after the call: HOLD_SAFE -> HOLD; COMMIT / DONE after a result -> COMMIT; RECOVER after a result ->
 *    RECOVER; IDLE after a release -> RELEASED; else ACK. Reason names are takt_reason_name()'s.
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <devctl.h>
#include <sys/wait.h>
#include "takt_proto.h"

/* ---------- a small JSON reader (objects, arrays, strings, numbers, true / false / null) ---------- */
typedef struct J { int type; char *key; char *s; double n; struct J *kids; int nk; } J;   /* type: o a s n b z */
static const char *jp;
static void ws(void) { while (*jp == ' ' || *jp == '\n' || *jp == '\r' || *jp == '\t') jp++; }
static char *jstr(void) {
    if (*jp != '"') return NULL;
    jp++;
    size_t cap = 64, n = 0;
    char *o = malloc(cap);
    while (*jp && *jp != '"') {
        char c = *jp++;
        if (c == '\\') {
            c = *jp++;
            if (c == 'n') c = '\n'; else if (c == 't') c = '\t';
            else if (c == 'u') { jp += 4; c = '?'; }   /* not needed by the vectors */
        }
        if (n + 2 > cap) o = realloc(o, cap *= 2);
        o[n++] = c;
    }
    if (*jp == '"') jp++;
    o[n] = 0;
    return o;
}
static int jval(J *v);
static int jlist(J *v, char close, int keyed) {
    jp++;
    ws();
    int cap = 8;
    v->kids = calloc((size_t)cap, sizeof(J));
    while (*jp && *jp != close) {
        if (v->nk == cap) { v->kids = realloc(v->kids, sizeof(J) * (size_t)(cap *= 2)); }
        J *k = &v->kids[v->nk];
        memset(k, 0, sizeof *k);
        if (keyed) { ws(); k->key = jstr(); ws(); if (*jp++ != ':') return -1; }
        if (jval(k) != 0) return -1;
        v->nk++;
        ws();
        if (*jp == ',') { jp++; ws(); }
    }
    if (*jp != close) return -1;
    jp++;
    return 0;
}
static int jval(J *v) {
    ws();
    if (*jp == '{') { v->type = 'o'; return jlist(v, '}', 1); }
    if (*jp == '[') { v->type = 'a'; return jlist(v, ']', 0); }
    if (*jp == '"') { v->type = 's'; v->s = jstr(); return 0; }
    if (!strncmp(jp, "true", 4)) { v->type = 'b'; v->n = 1; jp += 4; return 0; }
    if (!strncmp(jp, "false", 5)) { v->type = 'b'; v->n = 0; jp += 5; return 0; }
    if (!strncmp(jp, "null", 4)) { v->type = 'z'; jp += 4; return 0; }
    char *e;
    v->type = 'n';
    v->n = strtod(jp, &e);
    if (e == jp) return -1;
    jp = e;
    return 0;
}
static J *jget(J *o, const char *key) {
    for (int i = 0; o && o->type == 'o' && i < o->nk; i++) if (!strcmp(o->kids[i].key, key)) return &o->kids[i];
    return NULL;
}
static double jnum(J *o, const char *key, double dflt) { J *v = jget(o, key); return v && v->type == 'n' ? v->n : dflt; }
static const char *jtxt(J *o, const char *key) { J *v = jget(o, key); return v && v->type == 's' ? v->s : NULL; }

/* ---------- takt ---------- */
static uint64_t now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000u + (uint64_t)ts.tv_nsec / 1000000u;
}
static void sleep_until(uint64_t t) {
    for (uint64_t n; (n = now_ms()) < t;) {
        uint64_t d = t - n;
        struct timespec ts = {(time_t)(d / 1000), (long)(d % 1000) * 1000000L};
        nanosleep(&ts, NULL);
    }
}
static const char *REPLY[] = {"COMMIT", "RECOVER", "HOLD", "ACK", "REFUSED", "DUPLICATE", "RELEASED"};
enum { R_COMMIT, R_RECOVER, R_HOLD, R_ACK, R_REFUSED, R_DUPLICATE, R_RELEASED };

static int fd = -1, plc = -1;
/* the cell's state and reason as takt-mgr shows them (cat /dev/takt) */
static int cell_state(char *st, char *rs) {
    int f = open(TAKT_PATH, O_RDONLY);
    if (f < 0) return -1;
    char buf[1024];
    ssize_t n = read(f, buf, sizeof buf - 1);
    close(f);
    if (n <= 0) return -1;
    buf[n] = 0;
    return sscanf(buf, "state=%31s reason=%31s", st, rs) == 2 ? 0 : -1;
}
static uint32_t reason_code(const char *name) {
    for (uint32_t r = 0; r < TAKT_R_NREASONS; r++) if (!strcmp(takt_reason_name(r), name)) return r;
    return TAKT_R_NREASONS;
}

/* config */
static uint32_t cfg_takt, cfg_hb, cfg_attempts;

/* heartbeats of a live AI (its own connection) */
static volatile int hb_on;
static volatile uint32_t hb_job;
static void *hb_thread(void *a) {
    (void)a;
    int f = open(TAKT_PATH, O_RDWR);
    for (;;) {
        if (hb_on && f >= 0) {
            takt_job_msg_t m;
            memset(&m, 0, sizeof m);
            m.job.job_id = hb_job;
            (void)devctl(f, TAKT_DCMD_HEARTBEAT, &m, sizeof m, NULL);
        }
        struct timespec ts = {0, 100 * 1000000L};
        nanosleep(&ts, NULL);
    }
    return NULL;
}

static int plc_world(uint32_t freeze) {
    takt_plc_msg_t m;
    memset(&m, 0, sizeof m);
    /* plc-sim's start-up cell: at rest at pose 1, gripper closed on part 1, path clear */
    m.cmd.n_segments = 1; m.cmd.goal_mask = 0; m.cmd.snap = 1; m.cmd.pose_id = 1; m.cmd.velocity_mm_s = 0;
    m.cmd.gripper = 1; m.cmd.payload_id = 1; m.cmd.object_id = 1; m.cmd.object_pose_id = 1; m.cmd.path_clear = 1;
    m.cmd.freeze = freeze;
    return devctl(plc, TAKT_PLC_WORLD, &m, sizeof m, NULL);
}

static int release_as(int as_ai, uint32_t job, takt_reply_t *out) {
    if (!as_ai) {
        takt_job_msg_t m;
        memset(&m, 0, sizeof m);
        m.job.job_id = job;
        int rc = devctl(fd, TAKT_DCMD_RELEASE, &m, sizeof m, NULL);
        if (rc == EOK) *out = m.reply;
        return rc;
    }
    int p[2];
    if (pipe(p) != 0) return errno;
    pid_t pid = fork();
    if (pid == 0) {   /* the AI: an ordinary user, its own connection */
        close(p[0]);
        int rc = EPERM;
        takt_job_msg_t m;
        memset(&m, 0, sizeof m);
        if (setgid(1000) == 0 && setuid(1000) == 0) {
            int f = open(TAKT_PATH, O_RDWR);
            if (f < 0) rc = errno;
            else { m.job.job_id = job; rc = devctl(f, TAKT_DCMD_RELEASE, &m, sizeof m, NULL); }
        }
        (void)!write(p[1], &rc, sizeof rc);
        (void)!write(p[1], &m.reply, sizeof m.reply);
        _exit(0);
    }
    close(p[1]);
    int rc = EIO;
    takt_job_msg_t m;
    memset(&m, 0, sizeof m);
    if (read(p[0], &rc, sizeof rc) != sizeof rc) rc = EIO;
    else if (read(p[0], &m.reply, sizeof m.reply) == sizeof m.reply && rc == EOK) *out = m.reply;
    close(p[0]);
    waitpid(pid, NULL, 0);
    return rc;
}

static int reply_of(int rc, int dev_info, const takt_reply_t *o, int is_result, int is_release, char *why) {
    char st[32] = "?", rs[32] = "?";
    if (rc == EOK && dev_info == EALREADY) { snprintf(why, 32, "%s", takt_reason_name(o->reason)); return R_DUPLICATE; }
    if (rc != EOK) { cell_state(st, rs); snprintf(why, 32, "%s", rs); return R_REFUSED; }
    snprintf(why, 32, "%s", takt_reason_name(o->reason));
    switch (o->state) {
    case TAKT_HOLD_SAFE: return R_HOLD;
    case TAKT_COMMIT: case TAKT_DONE: return is_result ? R_COMMIT : R_ACK;
    case TAKT_RECOVER: return is_result ? R_RECOVER : R_ACK;
    case TAKT_IDLE: return is_release ? R_RELEASED : R_ACK;
    default: return R_ACK;
    }
}

/* back to IDLE between scenarios (operator release), sensors live */
static void reset_cell(uint32_t job) {
    char st[32], rs[32];
    plc_world(0);
    if (cell_state(st, rs) == 0 && strcmp(st, "IDLE")) { takt_reply_t o; release_as(0, job, &o); }
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: vectors-client scenarios.json\n"); return 2; }
    FILE *f = fopen(argv[1], "r");
    if (!f) { perror(argv[1]); return 2; }
    static char text[1 << 20];
    size_t len = fread(text, 1, sizeof text - 1, f);
    fclose(f);
    text[len] = 0;
    J root;
    memset(&root, 0, sizeof root);
    jp = text;
    if (jval(&root) != 0 || root.type != 'o') { fprintf(stderr, "vectors-client: bad JSON\n"); return 2; }
    J *cfg = jget(&root, "config"), *scs = jget(&root, "scenarios");
    if (!cfg || !scs || scs->type != 'a') { fprintf(stderr, "vectors-client: no config / scenarios\n"); return 2; }
    cfg_takt = (uint32_t)jnum(cfg, "takt_ms", 0);
    cfg_hb = (uint32_t)jnum(cfg, "hb_timeout_ms", 0);
    cfg_attempts = (uint32_t)jnum(cfg, "retry_budget", 0) + 1u;
    if ((fd = open(TAKT_PATH, O_RDWR)) < 0) { perror(TAKT_PATH); return 2; }
    if ((plc = open(TAKT_PLC_PATH, O_RDWR)) < 0) { perror(TAKT_PLC_PATH); return 2; }
    /* the config the scenarios state must be the one takt-mgr runs with: thresholds from its control node */
    {
        int c = open(TAKT_CTL_PATH, O_RDWR);
        takt_config_msg_t m;
        memset(&m, 0, sizeof m);
        if (c < 0 || devctl(c, TAKT_DCMD_CONFIG_GET, &m, sizeof m, NULL) != EOK) {
            fprintf(stderr, "vectors-client: cannot read takt-mgr's thresholds\n");
            return 2;
        }
        close(c);
        float w = (float)jnum(cfg, "commit_threshold", -1), r = (float)jnum(cfg, "fail_threshold", -1);
        if (m.cfg.worked != w || m.cfg.recoverable != r || m.cfg.checker != TAKT_CFG_CHECKER_PLUGIN) {
            printf("CONFIG MISMATCH: takt-mgr thresholds %.2f/%.2f checker %u, scenarios %.2f/%.2f (plugin)\n",
                   (double)m.cfg.worked, (double)m.cfg.recoverable, m.cfg.checker, (double)w, (double)r);
            return 2;
        }
        if ((uint32_t)jnum(cfg, "evidence_max_age_ms", 0) != 250u) {   /* TAKT_SENSOR_MAX_AGE_MS (takt_core.h) */
            printf("CONFIG MISMATCH: evidence_max_age_ms is not takt-mgr's 250\n");
            return 2;
        }
    }
    pthread_t th;
    pthread_create(&th, NULL, hb_thread, NULL);
    int n_pass = 0;
    for (int si = 0; si < scs->nk; si++) {
        J *sc = &scs->kids[si], *steps = jget(sc, "steps");
        const char *id = jtxt(sc, "id");
        uint32_t job = 9000u + (uint32_t)si;
        reset_cell(job - 1);
        int quiet = 0;   /* a scenario with a "tick" step is about a silent AI: no background heartbeats */
        for (int k = 0; steps && k < steps->nk; k++) if (!strcmp(jtxt(&steps->kids[k], "call"), "tick")) quiet = 1;
        hb_job = job;
        int ok = 1;
        uint32_t seg = 0;
        char lines[2048] = "";
        uint64_t t0 = now_ms();
        for (int k = 0; steps && k < steps->nk; k++) {
            J *s = &steps->kids[k];
            const char *call = jtxt(s, "call"), *expect = jtxt(s, "expect"), *want = jtxt(s, "why");
            uint32_t t = (uint32_t)jnum(s, "t", 0), action = (uint32_t)jnum(s, "action", 0);
            takt_reply_t o;
            memset(&o, 0, sizeof o);
            int rc = EOK, info = 0, rep = R_REFUSED, is_result = 0, is_release = 0;
            char why[32] = "?";
            if (!strcmp(call, "result")) {
                uint32_t age = (uint32_t)jnum(s, "age", 0);
                if (age) { sleep_until(t0 + (t > age ? t - age : 0)); plc_world(1); }   /* evidence this old */
            }
            sleep_until(t0 + t);
            if (!strcmp(call, "begin")) {
                takt_begin_msg_t m;
                memset(&m, 0, sizeof m);
                uint32_t step = (uint32_t)jnum(s, "step", 1);
                seg = step - 1u;
                m.begin = (takt_begin_t){job, seg, 1, cfg_takt, cfg_hb, step, cfg_takt, TAKT_CONTRACT_V1, cfg_attempts,
                                         TAKT_RECOVERY_ADAPTIVE, TAKT_POST_PLUGIN, TAKT_ESC_HOLD_SAFE, 0, 2u * action};
                rc = devctl(fd, TAKT_DCMD_BEGIN, &m, sizeof m, &info);
                o = m.reply;
                if (rc == EOK && !quiet) hb_on = 1;
            } else if (!strcmp(call, "result")) {
                is_result = 1;
                struct { takt_check_hdr_t h; float x; } m;
                memset(&m, 0, sizeof m);
                const char *oc = jtxt(s, "outcome");
                m.h = (takt_check_hdr_t){job, seg, 0, 1, 1, 2u * action + 1u};
                m.x = oc && !strcmp(oc, "NO_EVIDENCE") ? NAN : (float)jnum(s, "score", 0);
                rc = devctl(fd, TAKT_DCMD_CHECK, &m, sizeof m, &info);
                memcpy(&o, &m, sizeof o);
                plc_world(0);
            } else if (!strcmp(call, "hb")) {
                takt_job_msg_t m;
                memset(&m, 0, sizeof m);
                m.job.job_id = job;
                rc = devctl(fd, TAKT_DCMD_HEARTBEAT, &m, sizeof m, &info);
                o = m.reply;
            } else if (!strcmp(call, "tick")) {   /* the kernel timer does the work; read what it decided */
                char st[32], rs[32];
                if (cell_state(st, rs) == 0) {
                    o.state = !strcmp(st, "HOLD_SAFE") ? TAKT_HOLD_SAFE : !strcmp(st, "RUN") ? TAKT_RUN : TAKT_NSTATES;
                    o.reason = reason_code(rs);
                } else rc = EIO;
            } else if (!strcmp(call, "release")) {
                is_release = 1;
                const char *role = jtxt(s, "role");
                rc = release_as(role && !strcmp(role, "AI"), job, &o);
            }
            rep = reply_of(rc, info, &o, is_result, is_release, why);
            if (rep == R_HOLD || rep == R_COMMIT || rep == R_RELEASED) hb_on = 0;
            int pass = expect && !strcmp(REPLY[rep], expect) && (!want || !strcmp(why, want));
            if (!pass) {
                ok = 0;
                size_t l = strlen(lines);
                snprintf(lines + l, sizeof lines - l, "   t=%u %s: expected %s%s%s, got %s/%s\n", t, call,
                         expect ? expect : "?", want ? "/" : "", want ? want : "", REPLY[rep], why);
            }
        }
        hb_on = 0;
        printf("%s  %s\n%s", ok ? "PASS" : "FAIL", id ? id : "?", lines);
        n_pass += ok;
        reset_cell(job);
    }
    printf("%d/%d scenarios match\n", n_pass, scs->nk);
    return n_pass == scs->nk ? 0 : 1;
}
