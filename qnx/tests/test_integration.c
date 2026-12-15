/* test_integration.c — runs on the QNX guest against live takt-mgr, plc-sim and takt-bridge.
 * Start order (see scripts/guest_run_tests.sh): plc-sim, takt-mgr, takt-bridge, then this.
 * Pass/fail only. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#include <arpa/inet.h>
#include <netinet/in.h>
#include <stdio.h>
#include <fcntl.h>
#include <unistd.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <pthread.h>
#include "takt_client.h"
#include "takt_trace.h"
#include <pwd.h>
#include <sys/stat.h>
#include <math.h>
#include "takt_attacks.h"
#include <secpol/secpol.h>

static int n_pass, n_fail, cur_failed;
static const char *cur;
static int fd;
static char txt[4096];

#define CHECK(cond)                                                                    \
    do {                                                                               \
        if (!(cond) && !cur_failed) {                                                  \
            printf("FAIL %s: line %d: %s\n", cur, __LINE__, #cond);                    \
            cur_failed = 1;                                                            \
        }                                                                              \
    } while (0)
static const char *only;   /* optional: run just one test (argv[1]) */
#define RUN(name)                                                                      \
    do {                                                                               \
        if (only && strcmp(only, #name)) break;                                        \
        cur = #name; cur_failed = 0; name();                                           \
        if (cur_failed) n_fail++; else { n_pass++; printf("PASS %s\n", #name); }       \
    } while (0)

static int state_is(const char *s) {
    char want[64];
    snprintf(want, sizeof want, "state=%s ", s);
    return tk_read(TAKT_PATH, txt, sizeof txt) > 0 && strncmp(txt, want, strlen(want)) == 0;
}
static takt_plc_status_t plc(void) {
    takt_plc_status_t st;
    memset(&st, 0xff, sizeof st);
    tk_plc(TAKT_PLC_GET, &st);
    return st;
}

static void read_idle_state(void) {
    CHECK(state_is("IDLE"));
    CHECK(strstr(txt, "checker=goal_fraction") != NULL);
}
static void abilities_dropped(void) {
    tk_read(TAKT_PATH, txt, sizeof txt);
    /* without a policy takt-mgr drops its own abilities; with one it switches to the policy's run type */
    CHECK(strstr(txt, "abilities=dropped pathspace_probe=denied") != NULL ||
          (strstr(txt, "abilities=policy pathspace_probe=denied") != NULL && strstr(txt, "secpol=on type=") != NULL));
}
static void plc_read_text(void) {
    CHECK(tk_read(TAKT_PLC_PATH, txt, sizeof txt) > 0);
    CHECK(strstr(txt, "fixture=") && strstr(txt, "line=running") && strstr(txt, "line_stops="));
}
static void happy_path_commit_done(void) {
    takt_reply_t r;
    takt_plc_status_t p0 = plc();
    CHECK(tk_begin(fd, 101, 0, 3, 60000, 5000, 10, &r) == EOK && r.state == TAKT_RUN);
    takt_plc_status_t p1 = plc();
    CHECK(p1.clamped == 1 && p1.clamp_count == p0.clamp_count + 1);
    for (uint32_t s = 0; s < 3; s++) {
        if (s > 0) CHECK(tk_begin(fd, 101, s, 3, 60000, 5000, 10 + s, &r) == EOK && r.state == TAKT_RUN);
        CHECK(tk_verdict(fd, 101, s, TAKT_V_WORKED, (1u << s) - 1, &r) == EOK);
        CHECK(r.state == (s == 2 ? TAKT_DONE : TAKT_COMMIT));
    }
    CHECK(plc().clamped == 0);
    CHECK(tk_release(fd, 101, &r) == EOK && r.state == TAKT_IDLE);
    CHECK(state_is("IDLE"));
}
static void check_adaptive_rollback(void) {
    /* RUN -> CHECK -> COMMIT twice, then the insert segment fails with the grasp lost:
       RUN -> CHECK -> RECOVER(target 0) -> re-run 0..2 -> DONE */
    takt_reply_t r;
    float x[20 * 4];
    CHECK(tk_begin(fd, 102, 0, 3, 60000, 5000, 200, &r) == EOK);
    tk_window(x, 20, 4, 20);
    CHECK(tk_check(fd, 102, 0, 0x0, 20, 4, x, &r) == EOK);
    CHECK(r.state == TAKT_COMMIT && r.verdict == TAKT_V_WORKED && r.score_milli == 1000);
    CHECK(tk_begin(fd, 102, 1, 3, 60000, 5000, 201, &r) == EOK);
    CHECK(tk_check(fd, 102, 1, 0x1, 20, 4, x, &r) == EOK && r.state == TAKT_COMMIT);
    CHECK(tk_begin(fd, 102, 2, 3, 60000, 5000, 202, &r) == EOK);
    /* 12 Dec rule: a failure (score at or below 0.2) is retried; 0.5 would now be "unsure" and hold */
    tk_window(x, 20, 4, 1);   /* 1 of the last 10 frames holds -> 0.1 -> a failure, retries left -> RECOVER */
    CHECK(tk_check(fd, 102, 2, 0x2 /* grasp goal lost */, 20, 4, x, &r) == EOK);
    CHECK(r.state == TAKT_RECOVER && r.verdict == TAKT_V_RECOVERABLE && r.score_milli == 100);
    CHECK(r.next_segment == 0 && r.pose_id == 200);
    tk_read(TAKT_PATH, txt, sizeof txt);   /* history shows the last 8 transitions: look now */
    CHECK(strstr(txt, "RUN->CHECK (result, seg 2)") != NULL);
    CHECK(strstr(txt, "CHECK->RECOVER (retry_in_budget, seg 2)") != NULL);   /* 12 Dec: was (recoverable) */
    CHECK(tk_begin(fd, 102, 1, 3, 60000, 5000, 0, &r) == EPROTO);   /* must go back to 0 */
    tk_window(x, 20, 4, 20);
    for (uint32_t s = 0; s < 3; s++) {
        CHECK(tk_begin(fd, 102, s, 3, 60000, 5000, 0, &r) == EOK);
        CHECK(tk_check(fd, 102, s, (1u << s) - 1, 20, 4, x, &r) == EOK);
    }
    CHECK(r.state == TAKT_DONE);
    tk_read(TAKT_PATH, txt, sizeof txt);
    CHECK(strstr(txt, "COMMIT->DONE") != NULL);
    CHECK(tk_release(fd, 102, &r) == EOK);
}
static void check_failed_hold_safe_line_stop(void) {
    takt_reply_t r;
    float x[10 * 2];
    takt_plc_status_t p0 = plc();
    CHECK(tk_begin(fd, 103, 0, 2, 60000, 5000, 1, &r) == EOK);
    /* 12 Dec rule: a checker score never means "unrecoverable" any more; an unsure score holds for a person (a score of
     * 0 is now a failure that is retried). Same hold, same line stop. */
    tk_window(x, 10, 2, 5);
    CHECK(tk_check(fd, 103, 0, 0, 10, 2, x, &r) == EOK);
    CHECK(r.state == TAKT_HOLD_SAFE && r.reason == TAKT_R_UNSURE && r.verdict == TAKT_V_UNSURE);
    takt_plc_status_t p1 = plc();
    CHECK(p1.line_running == 0 && p1.line_stops == p0.line_stops + 1 && p1.clamped == 1);
    CHECK(tk_begin(fd, 103, 0, 2, 60000, 5000, 1, &r) == EBUSY);
    CHECK(tk_hb(fd, 103, &r) == EOK && r.state == TAKT_HOLD_SAFE);
    CHECK(tk_release(fd, 103, &r) == EOK && r.state == TAKT_IDLE);
    CHECK(plc().line_running == 1);
}
static void watchdog_hold_safe_when_heartbeats_stop(void) {
    takt_reply_t r;
    takt_plc_status_t p0 = plc();
    CHECK(tk_begin(fd, 104, 0, 3, 600000, 500, 1, &r) == EOK);
    for (int i = 0; i < 30; i++) {   /* heartbeats every 50 ms: watchdog must stay quiet */
        CHECK(tk_hb(fd, 104, &r) == EOK && r.state == TAKT_RUN);
        tk_msleep(50);
    }
    CHECK(state_is("RUN"));
    tk_msleep(1500);                 /* heartbeats stop */
    CHECK(state_is("HOLD_SAFE"));
    CHECK(strstr(txt, "reason=watchdog") != NULL);
    CHECK(strstr(txt, "RUN->HOLD_SAFE (watchdog") != NULL);
    takt_plc_status_t p1 = plc();
    CHECK(p1.line_running == 0 && p1.line_stops == p0.line_stops + 1);
    CHECK(tk_verdict(fd, 104, 0, TAKT_V_WORKED, 0, &r) == EPROTO);
    CHECK(tk_release(fd, 104, &r) == EOK && plc().line_running == 1);
}
/* an AI that stays alive (heartbeats every 50 ms) but never finishes the segment: the deadline, not the watchdog */
static void deadline_hold_safe_while_heartbeating(void) {
    takt_reply_t r;
    takt_plc_status_t p0 = plc();
    CHECK(tk_begin_d(fd, 118, 0, 3, 600000, 500, 1, 600, &r) == EOK);
    int held = 0;
    for (int i = 0; i < 40 && !held; i++) {   /* 2 s of heartbeats */
        CHECK(tk_hb(fd, 118, &r) == EOK);
        held = r.state == TAKT_HOLD_SAFE;
        tk_msleep(50);
    }
    CHECK(held);
    CHECK(state_is("HOLD_SAFE") && strstr(txt, "reason=deadline") != NULL);
    CHECK(strstr(txt, "RUN->HOLD_SAFE (deadline") != NULL);
    takt_plc_status_t p1 = plc();
    CHECK(p1.line_running == 0 && p1.line_stops == p0.line_stops + 1);
    CHECK(tk_verdict(fd, 118, 0, TAKT_V_WORKED, 0, &r) == EPROTO);   /* a late verdict changes nothing */
    CHECK(tk_release(fd, 118, &r) == EOK && plc().line_running == 1);
}
static void begin_without_deadline_rejected(void) {
    takt_reply_t r;
    CHECK(tk_begin_d(fd, 119, 0, 2, 600000, 500, 1, 0, &r) == EINVAL);
    CHECK(state_is("IDLE"));
}
/* ---------- action contract ---------- */
static int plc_world(uint32_t nseg, uint32_t mask) {   /* the simulated physical cell (root / operator only) */
    takt_plc_msg_t m; memset(&m, 0, sizeof m);
    m.cmd.n_segments = nseg; m.cmd.goal_mask = mask;
    int pf = open(TAKT_PLC_PATH, O_RDWR);
    if (pf < 0) return errno;
    int rc = devctl(pf, TAKT_PLC_WORLD, &m, sizeof m, NULL);
    close(pf);
    return rc;
}
static takt_begin_t contract_begin(uint32_t job, uint32_t post, uint32_t pre) {
    takt_begin_t b = {job, 0, 1, 600000, 500, 1, 30000, TAKT_CONTRACT_V1, 2, TAKT_RECOVERY_ADAPTIVE, post,
                      TAKT_ESC_HOLD_SAFE, pre, 0};
    return b;
}
static void contract_incomplete_rejected(void) {
    takt_reply_t r;
    takt_begin_t b = contract_begin(130, TAKT_POST_CLIENT, 0); b.attempts = 0;   /* no retry budget */
    CHECK(tk_begin_raw(fd, &b, &r) == EINVAL);
    b = contract_begin(130, TAKT_POST_CLIENT, 0); b.contract = 0;
    CHECK(tk_begin_raw(fd, &b, &r) == EINVAL);
    b = contract_begin(130, TAKT_POST_CLIENT, 0); b.escalation = 0;
    CHECK(tk_begin_raw(fd, &b, &r) == EINVAL);
    CHECK(state_is("IDLE"));
}
static void contract_mgr_checker_refuses_client_result(void) {
    takt_reply_t r;
    takt_begin_t b = contract_begin(131, TAKT_POST_BUILTIN, 0);
    CHECK(tk_begin_raw(fd, &b, &r) == EOK && r.state == TAKT_RUN);
    CHECK(tk_result(fd, 131, 0, TAKT_V_WORKED, 0, &r) == EPERM);   /* the AI may not judge this step itself */
    CHECK(state_is("RUN"));
    float x[20];
    for (int f = 0; f < 10; f++) { x[f * 2] = 1.0f; x[f * 2 + 1] = 0.1f * (float)f; }
    CHECK(tk_check(fd, 131, 0, 0, 10, 2, x, &r) == EOK && r.state == TAKT_DONE);
    CHECK(tk_release(fd, 131, &r) == EOK);
}
static void contract_unloaded_checker_rejected(void) {
    takt_reply_t r;
    takt_begin_t b = contract_begin(132, TAKT_POST_PLUGIN, 0);   /* plain start: no plugin loaded */
    CHECK(tk_begin_raw(fd, &b, &r) == ENOENT);
    CHECK(state_is("IDLE"));
}
static void contract_precondition_reads_cell_sensor(void) {
    takt_reply_t r;
    takt_plc_status_t p0 = plc();
    takt_begin_t b = contract_begin(133, TAKT_POST_CLIENT, 0x4);
    CHECK(plc_world(3, 0x0) == EOK);
    CHECK(tk_begin_raw(fd, &b, &r) == EAGAIN && state_is("IDLE"));   /* the part is not there: the job does not start */
    CHECK(plc_world(3, 0x4) == EOK);
    CHECK(tk_begin_raw(fd, &b, &r) == EOK && r.state == TAKT_RUN);
    CHECK(tk_release(fd, 133, &r) == EOK);
    plc_world(p0.n_segments, p0.goal_mask);
}
/* ---------- verified checkpoint ---------- */
static int plc_snapshot(uint32_t payload, uint32_t gripper, uint32_t path, uint32_t freeze) {
    takt_plc_status_t p0 = plc();
    takt_plc_msg_t m; memset(&m, 0, sizeof m);
    m.cmd.n_segments = p0.n_segments; m.cmd.goal_mask = p0.goal_mask;
    m.cmd.snap = 1; m.cmd.pose_id = 1; m.cmd.velocity_mm_s = 0; m.cmd.gripper = gripper; m.cmd.payload_id = payload;
    m.cmd.object_id = 1; m.cmd.object_pose_id = 1; m.cmd.path_clear = path; m.cmd.freeze = freeze;
    int pf = open(TAKT_PLC_PATH, O_RDWR);
    if (pf < 0) return errno;
    int rc = devctl(pf, TAKT_PLC_WORLD, &m, sizeof m, NULL);
    close(pf);
    return rc;
}
static void cell_normal(void) { plc_snapshot(1, 1, 1, 0); }
static void freeze_sensors(void);
static void (*const freeze_sensors_fn)(void) = freeze_sensors;
/* segment 0 committed, segment 1 started (its checkpoint taken from a normal cell), then `mess` changes the cell and
 * segment 1 fails RECOVERABLE with segment 0's goal still holding */
static void checkpoint_case(uint32_t job, void (*mess)(void)) {
    /* 12 Dec rule order: stale evidence holds before the checkpoint check, so frozen sensors give stale_sensor */
    int stale = mess == freeze_sensors_fn;
    takt_reply_t r;
    takt_plc_status_t p0 = plc();
    cell_normal();
    CHECK(tk_begin(fd, job, 0, 3, 600000, 1000, 1, &r) == EOK);
    CHECK(tk_verdict(fd, job, 0, TAKT_V_WORKED, 0, &r) == EOK && r.state == TAKT_COMMIT);
    CHECK(tk_begin(fd, job, 1, 3, 600000, 1000, 2, &r) == EOK);
    mess();
    CHECK(tk_verdict(fd, job, 1, TAKT_V_RECOVERABLE, 0x1, &r) == EOK);
    CHECK(r.state == TAKT_HOLD_SAFE && r.reason == (stale ? TAKT_R_STALE_SENSOR : TAKT_R_CHECKPOINT));   /* no rollback */
    CHECK(state_is("HOLD_SAFE") && strstr(txt, stale ? "reason=stale_sensor" : "reason=checkpoint") != NULL);
    takt_plc_status_t p1 = plc();
    CHECK(p1.line_running == 0 && p1.line_stops == p0.line_stops + 1);
    CHECK(tk_release(fd, job, &r) == EOK);
    cell_normal();
}
static void drop_part(void) { plc_snapshot(0, 0, 1, 0); }
static void freeze_sensors(void) { plc_snapshot(1, 1, 1, 1); tk_msleep(500);   /* past the 250 ms sensor age limit */ }
static void block_path(void) { plc_snapshot(1, 1, 0, 0); }
/* ---------- stale sensor and action IDs (over devctl) ---------- */
static void stale_sensor_refuses_new_job(void) {
    takt_reply_t r;
    plc_snapshot(1, 1, 1, 1);   /* sensors stop updating */
    tk_msleep(500);             /* past the 250 ms sensor age limit */
    CHECK(tk_begin(fd, 150, 0, 2, 600000, 1000, 1, &r) == EAGAIN && state_is("IDLE"));
    cell_normal();
    CHECK(tk_begin(fd, 150, 0, 2, 600000, 1000, 1, &r) == EOK && r.state == TAKT_RUN);
    CHECK(tk_release(fd, 150, &r) == EOK);
}
static void stale_sensor_mid_job_holds_safe(void) {
    takt_reply_t r;
    takt_plc_status_t p0 = plc();
    cell_normal();
    CHECK(tk_begin(fd, 151, 0, 2, 600000, 1000, 1, &r) == EOK);
    CHECK(tk_verdict(fd, 151, 0, TAKT_V_WORKED, 0, &r) == EOK && r.state == TAKT_COMMIT);
    plc_snapshot(1, 1, 1, 1);
    tk_msleep(500);
    CHECK(tk_begin(fd, 151, 1, 2, 600000, 1000, 2, &r) == EOK);
    CHECK(r.state == TAKT_HOLD_SAFE && r.reason == TAKT_R_STALE_SENSOR);
    CHECK(state_is("HOLD_SAFE") && strstr(txt, "reason=stale_sensor") != NULL);
    takt_plc_status_t p1 = plc();
    CHECK(p1.line_running == 0 && p1.line_stops == p0.line_stops + 1);
    CHECK(tk_release(fd, 151, &r) == EOK);
    cell_normal();
}
static int dv(int cmd, void *m, size_t len, int *info) { *info = -1; return devctl(fd, cmd, m, len, info); }
static void action_id_repeat_applied_once(void) {
    takt_begin_msg_t b1, b2; takt_reply_t r;
    int info;
    takt_plc_status_t p0 = plc();
    memset(&b1, 0, sizeof b1);
    b1.begin = (takt_begin_t){152, 0, 2, 600000, 1000, 1, 600000, TK_CONTRACT, 9001};
    b2 = b1;
    CHECK(dv(TAKT_DCMD_BEGIN, &b1, sizeof b1, &info) == EOK && info == 0 && b1.reply.state == TAKT_RUN);
    CHECK(dv(TAKT_DCMD_BEGIN, &b2, sizeof b2, &info) == EOK && info == EALREADY);
    CHECK(memcmp(&b1.reply, &b2.reply, sizeof(takt_reply_t)) == 0);
    CHECK(plc().clamp_count == p0.clamp_count + 1);   /* clamped once */
    /* 8a: the verdicts go through CHECK (RESULT is the checker type's only); the action id is in the CHECK header */
    static union { takt_check_msg_t m; char raw[sizeof(takt_check_msg_t) + 80 * sizeof(float)]; } c1, c2, c3;
    float xw[20 * 4], xf[20 * 4];
    tk_window(xw, 20, 4, 20); tk_window(xf, 20, 4, 0);
    memset(&c1, 0, sizeof c1);
    c1.m.hdr = (takt_check_hdr_t){152, 0, 0, 20, 4, 9002};
    memcpy(c1.raw + sizeof(takt_check_hdr_t), xw, sizeof xw);
    c2 = c1;
    size_t cl = sizeof(takt_check_hdr_t) + sizeof xw;
    CHECK(dv(TAKT_DCMD_CHECK, &c1, cl, &info) == EOK && info == 0 && c1.m.reply.state == TAKT_COMMIT);
    CHECK(dv(TAKT_DCMD_CHECK, &c2, cl, &info) == EOK && info == EALREADY && c2.m.reply.state == TAKT_COMMIT);
    CHECK(plc().commits == p0.commits + 1);           /* committed to the PLC once */
    CHECK(state_is("COMMIT") && strstr(txt, "duplicates=") != NULL);
    memset(&c3, 0, sizeof c3);
    c3.m.hdr = (takt_check_hdr_t){152, 0, 0, 20, 4, 9002};   /* same id, other command (a failing window) */
    memcpy(c3.raw + sizeof(takt_check_hdr_t), xf, sizeof xf);
    CHECK(dv(TAKT_DCMD_CHECK, &c3, cl, &info) == EEXIST && state_is("COMMIT"));
    CHECK(tk_release(fd, 152, &r) == EOK);
}
static void checkpoint_part_dropped_during_retry(void) { checkpoint_case(140, drop_part); }
static void checkpoint_stale_sensors(void) { checkpoint_case(141, freeze_sensors); }
static void checkpoint_path_blocked(void) { checkpoint_case(142, block_path); }
static void watchdog_in_commit_state(void) {
    takt_reply_t r;
    CHECK(tk_begin(fd, 107, 0, 2, 600000, 500, 1, &r) == EOK);
    CHECK(tk_verdict(fd, 107, 0, TAKT_V_WORKED, 0, &r) == EOK && r.state == TAKT_COMMIT);
    tk_msleep(1500);
    CHECK(state_is("HOLD_SAFE") && strstr(txt, "COMMIT->HOLD_SAFE (watchdog") != NULL);
    CHECK(tk_release(fd, 107, &r) == EOK);
}
/* Watchdog under CPU load. Every CPU runs a priority-15 busy loop (above the normal priority 10 that
 * takt-mgr's main thread runs at). Ordering is forced so the load is in place BEFORE the job starts:
 *   hogs 1..n-1 raise to 15, signal "ready" on a pipe, spin for 4 s;
 *   hog 0 raises to 15, waits for all ready signals, notes the PLC line-stop counter, sends BEGIN
 *   (heartbeat timeout 300 ms), spins 1.5 s sending no heartbeats, then reads the PLC counter again.
 * Hog 0 observes through plc-sim, NOT /dev/takt: a priority-15 message to takt-mgr would itself boost
 * takt-mgr's thread to 15 (QNX priority inheritance) and let it finish the queued watchdog pulse, which
 * hides whether the watchdog ran on its own. The line stop is sent by takt-mgr only when it enters HOLD_SAFE.
 * Pass = the line was stopped during the load, i.e. the watchdog ran at its own pulse priority (21).
 * Exit codes of hog 0: 0 pass, 1 line not stopped yet (watchdog starved), 2 BEGIN failed,
 * 3 setschedprio failed, 4 PLC read failed. Pass/fail only; no timing recorded. */
static int spin_ms(int ms) {
    struct timespec t0, t;
    clock_gettime(CLOCK_MONOTONIC, &t0);
    do { clock_gettime(CLOCK_MONOTONIC, &t); }
    while ((t.tv_sec - t0.tv_sec) * 1000 + (t.tv_nsec - t0.tv_nsec) / 1000000 < ms);
    return 0;
}
static int load_hog0_exit = -1;
static void watchdog_fires_under_cpu_load(void) {
    takt_reply_t r;
    long ncpu = sysconf(_SC_NPROCESSORS_ONLN);
    int n = (int)(ncpu < 1 ? 1 : (ncpu > 16 ? 16 : ncpu));
    int pfd[2];
    CHECK(pipe(pfd) == 0);
    pid_t kids[16];
    for (int i = 0; i < n; i++) {
        kids[i] = fork();
        if (kids[i] != 0) continue;
        if (pthread_setschedprio(pthread_self(), 15) != EOK) _exit(3);
        if (i != 0) {
            char c = 1;
            write(pfd[1], &c, 1);
            spin_ms(4000);
            _exit(0);
        }
        for (int got = 0; got < n - 1;) {   /* a read error must end the hog, never spin it at priority 15 */
            char c;
            ssize_t k = read(pfd[0], &c, 1);
            if (k == 1) got++;
            else if (k == 0 || errno != EINTR) _exit(5);
        }
        takt_plc_status_t p0, p1;
        if (tk_plc(TAKT_PLC_GET, &p0) != EOK) _exit(4);
        int dfd = open(TAKT_PATH, O_RDWR);
        if (dfd < 0 || tk_begin(dfd, 109, 0, 3, 600000, 300, 1, NULL) != EOK) _exit(2);
        spin_ms(1500);   /* no heartbeats; every CPU busy at priority 15 */
        if (tk_plc(TAKT_PLC_GET, &p1) != EOK) _exit(4);
        _exit(p1.line_stops == p0.line_stops + 1 && p1.line_running == 0 ? 0 : 1);
    }
    close(pfd[0]); close(pfd[1]);
    for (int i = 0; i < n; i++) {
        int st;
        waitpid(kids[i], &st, 0);
        if (i == 0) load_hog0_exit = WIFEXITED(st) ? WEXITSTATUS(st) : 99;
    }
    printf("  (cpus=%d, hog 0 exit %d: 0 = line stopped by the watchdog during the load, 1 = not yet)\n", n,
           load_hog0_exit);
    CHECK(load_hog0_exit == 0);
    CHECK(state_is("HOLD_SAFE") && strstr(txt, "reason=watchdog") != NULL);   /* after the load, in any mode */
    CHECK(strstr(txt, "watchdog_prio=21") != NULL);
    takt_reply_t rr;
    tk_release(fd, 109, &rr);
    (void)r;
}
static void budget_hold_safe(void) {
    takt_reply_t r;
    CHECK(tk_begin(fd, 105, 0, 3, 800, 5000, 1, &r) == EOK);
    int held = 0;
    for (int i = 0; i < 60 && !held; i++) {   /* keep heartbeating; the cycle budget must still stop it */
        tk_hb(fd, 105, &r);
        held = r.state == TAKT_HOLD_SAFE;
        tk_msleep(50);
    }
    CHECK(held);
    CHECK(state_is("HOLD_SAFE") && strstr(txt, "reason=budget") != NULL);
    CHECK(tk_release(fd, 105, &r) == EOK);
}
static void protocol_errors(void) {
    takt_reply_t r;
    float x[4] = {1, 1, 1, 1};
    CHECK(state_is("IDLE"));
    /* 8a: RESULT from anyone but the checker type is refused first (was EPROTO here); the CHECK below keeps the
     * IDLE protocol error covered */
    CHECK(tk_result(fd, 1, 0, TAKT_V_WORKED, 0, &r) == EPERM);
    CHECK(tk_check(fd, 1, 0, 0, 2, 2, x, &r) == EPROTO);
    CHECK(tk_begin(fd, 1, 1, 3, 1000, 100, 0, &r) == EINVAL);
    CHECK(tk_hb(fd, 1, &r) == EPROTO);
    CHECK(tk_begin(fd, 106, 0, 3, 60000, 5000, 0, &r) == EOK);
    CHECK(tk_check(fd, 106, 0, 0, 0, 2, x, &r) == EINVAL);                      /* empty window */
    static float big[TAKT_CHECK_MAX_VALUES + 16];
    CHECK(tk_check(fd, 106, 0, 0, TAKT_CHECK_MAX_VALUES + 16, 1, big, &r) == EINVAL);  /* too large */
    CHECK(tk_result(fd, 999, 0, TAKT_V_WORKED, 0, &r) == EPERM);
    CHECK(state_is("RUN"));
    CHECK(tk_release(fd, 106, &r) == EOK && state_is("IDLE"));
}

/* ---- CHECK window cap (TAKT_CHECK_MAX_VALUES = 2048: the Goal 02 R9 checker's 128 x 16 window) ---- */
static void check_window_at_cap_accepted(void) {
    static float w[TAKT_CHECK_MAX_VALUES];
    takt_reply_t r;
    for (int f = 0; f < 128; f++)
        for (int j = 0; j < 16; j++) w[f * 16 + j] = j == 0 ? 1.0f : 0.001f * (float)(f + j);
    CHECK(128 * 16 == TAKT_CHECK_MAX_VALUES);
    CHECK(tk_begin(fd, 110, 0, 1, 60000, 5000, 1, &r) == EOK);
    CHECK(tk_check(fd, 110, 0, 0, 128, 16, w, &r) == EOK);          /* exactly at the cap */
    CHECK(r.state == TAKT_DONE && r.verdict == TAKT_V_WORKED && r.score_milli == 1000);
    CHECK(tk_release(fd, 110, &r) == EOK);
}
static void check_window_just_over_cap_rejected(void) {
    static float w[TAKT_CHECK_MAX_VALUES + 16];
    takt_reply_t r;
    for (int i = 0; i < TAKT_CHECK_MAX_VALUES + 16; i++) w[i] = 1.0f;
    CHECK(tk_begin(fd, 111, 0, 1, 60000, 5000, 1, &r) == EOK);
    CHECK(tk_check(fd, 111, 0, 0, TAKT_CHECK_MAX_VALUES + 1, 1, w, &r) == EINVAL);   /* cap + 1 */
    CHECK(tk_check(fd, 111, 0, 0, 129, 16, w, &r) == EINVAL);                         /* one frame too many */
    CHECK(state_is("RUN"));                                                           /* nothing changed */
    CHECK(tk_check(fd, 111, 0, 0, 128, 16, w, &r) == EOK && r.state == TAKT_DONE);    /* the cap still works */
    CHECK(tk_release(fd, 111, &r) == EOK);
}

/* ---- per-step trace ---- */
static char trace_file[256];
static int find_trace(void) {
    char b[4096];
    if (tk_read(TAKT_PATH, b, sizeof b) <= 0) return -1;
    char *p = strstr(b, "trace=");
    if (!p || !strncmp(p + 6, "off", 3)) return -1;
    return sscanf(p + 6, "%255s", trace_file) == 1 ? 0 : -1;
}
/* takt-mgr writes the file from a separate thread: wait (up to 2 s) until the file holds what it has served */
static void trace_sync(void) {
    struct stat a, b;
    for (int i = 0; i < 40; i++) {
        int fd2 = open(TAKT_PATH "/trace", O_RDONLY);
        long served = 0, k; char buf[4096];
        if (fd2 >= 0) { while ((k = read(fd2, buf, sizeof buf)) > 0) served += k; close(fd2); }
        if (stat(trace_file, &a) == 0 && (fd2 < 0 || a.st_size >= served)) return;
        tk_msleep(50);
    }
    (void)b;
}
/* the trace is append-only and survives across runs: tests only look at records written after they start */
static long trace_mark(void) {
    trace_sync();
    FILE *f = fopen(trace_file, "r");
    if (!f) return 0;
    fseek(f, 0, SEEK_END);
    long off = ftell(f);
    fclose(f);
    return off;
}
static long mark;
/* the trace records of one job written since `mark`, in order: "event/action/verdict/to/outcome/reason" strings */
static int job_records(unsigned job, char out[][96], int max) {
    trace_sync();
    FILE *f = fopen(trace_file, "r");
    if (!f) return -1;
    fseek(f, mark, SEEK_SET);
    char line[TAKT_TRACE_LINE_MAX], pat[32];
    snprintf(pat, sizeof pat, "\"job\":%u,", job);
    int n = 0;
    while (fgets(line, sizeof line, f) && n < max) {
        if (!strstr(line, pat)) continue;
        char ev[24] = "", ac[24] = "", v[24] = "", oc[24] = "", rs[24] = "";
        unsigned long long to = 0;
        takt_trace_get_s(line, "event", ev, sizeof ev); takt_trace_get_s(line, "action", ac, sizeof ac);
        takt_trace_get_s(line, "verdict", v, sizeof v); takt_trace_get_s(line, "outcome", oc, sizeof oc);
        takt_trace_get_s(line, "reason", rs, sizeof rs);
        const char *tp = strstr(line, "\"to\":");
        long tv = tp ? strtol(tp + 5, NULL, 10) : -9;
        (void)to;
        snprintf(out[n++], 96, "%s/%s/%s/%ld/%s/%s", ev, ac, v, tv, oc, rs);
    }
    fclose(f);
    return n;
}
static void trace_records_every_step_of_a_rollback_job(void) {
    CHECK(find_trace() == 0);
    mark = trace_mark();
    takt_reply_t r;
    float x[20 * 4];
    tk_window(x, 20, 4, 20);
    CHECK(tk_begin(fd, 301, 0, 2, 60000, 5000, 1, &r) == EOK);
    CHECK(tk_check(fd, 301, 0, 0, 20, 4, x, &r) == EOK);                 /* commit 0 */
    CHECK(tk_begin(fd, 301, 1, 2, 60000, 5000, 2, &r) == EOK);
    tk_window(x, 20, 4, 1);   /* 12 Dec: a failure (0.1) is retried; 0.5 would now hold (unsure) */
    CHECK(tk_check(fd, 301, 1, 0x0, 20, 4, x, &r) == EOK);               /* recoverable, grasp lost: rollback to 0 */
    tk_window(x, 20, 4, 20);
    CHECK(tk_begin(fd, 301, 0, 2, 60000, 5000, 0, &r) == EOK);
    CHECK(tk_check(fd, 301, 0, 0, 20, 4, x, &r) == EOK);
    CHECK(tk_begin(fd, 301, 1, 2, 60000, 5000, 0, &r) == EOK);
    CHECK(tk_verdict(fd, 301, 1, TAKT_V_WORKED, 1, &r) == EOK && r.state == TAKT_DONE);   /* 8a: via CHECK (was RESULT) */
    CHECK(tk_release(fd, 301, &r) == EOK);
    char rec[16][96];
    int n = job_records(301, rec, 16);
    const char *want[] = {"begin/run//-1//begin", "check/commit/WORKED/1//worked", "begin/run//-1//begin",
                          "check/rollback/RECOVERABLE/0//retry_in_budget",   /* 12 Dec: was recoverable */ "begin/run//-1//begin", "check/commit/WORKED/1//worked",
                          "begin/run//-1//begin", "check/done/WORKED/-1//worked", "outcome///-1/done/worked",   /* 8a: was result/done */
                          "release/release//-1//release"};
    CHECK(n == 10);
    for (int i = 0; i < n && i < 10; i++)
        if (strcmp(rec[i], want[i])) { printf("  record %d: got %s want %s\n", i, rec[i], want[i]); CHECK(0); }
}
static void trace_records_watchdog_outcome(void) {
    mark = trace_mark();
    takt_reply_t r;
    CHECK(tk_begin(fd, 302, 0, 3, 600000, 300, 1, &r) == EOK);
    tk_msleep(1200);   /* no heartbeats */
    CHECK(state_is("HOLD_SAFE"));
    CHECK(tk_release(fd, 302, &r) == EOK);
    char rec[8][96];
    int n = job_records(302, rec, 8);
    CHECK(n == 4);
    if (n == 4) {
        CHECK(!strcmp(rec[1], "watchdog/hold_safe//-1//watchdog"));
        CHECK(!strcmp(rec[2], "outcome///-1/hold_safe/watchdog"));
    }
}
static void trace_records_operator_abort(void) {
    mark = trace_mark();
    takt_reply_t r;
    CHECK(tk_begin(fd, 303, 0, 3, 600000, 5000, 1, &r) == EOK);
    CHECK(tk_release(fd, 303, &r) == EOK);
    char rec[8][96];
    int n = job_records(303, rec, 8);
    CHECK(n == 3 && !strcmp(rec[2], "outcome///-1/aborted/release"));
}
static void trace_chain_intact_and_head_matches(void) {
    trace_sync();
    FILE *f = fopen(trace_file, "r");
    CHECK(f != NULL);
    if (!f) return;
    char line[TAKT_TRACE_LINE_MAX], prev[65];
    memset(prev, '0', 64); prev[64] = 0;
    int n = 0, bad = 0;
    while (fgets(line, sizeof line, f)) { n++; if (takt_trace_verify_line(line, prev) != 0) bad++; }
    fclose(f);
    CHECK(n > 10 && bad == 0);
    char b[4096];
    tk_read(TAKT_PATH, b, sizeof b);
    char *h = strstr(b, " head=");
    CHECK(h && !strncmp(h + 6, prev, 64));
}
static void trace_unprivileged_client_cannot_alter(void) {
    int policy = tk_read(TAKT_PATH, txt, sizeof txt) > 0 && strstr(txt, "secpol=on type=") != NULL;
    pid_t k = fork();
    if (k == 0) {
        struct passwd *pw = getpwuid(1000);
        if (setgid(pw ? pw->pw_gid : 1000) || setuid(1000)) _exit(10);
        int bad = 0;
        if (open(trace_file, O_WRONLY | O_APPEND) >= 0) bad |= 1;
        if (open(trace_file, O_WRONLY | O_TRUNC) >= 0) bad |= 2;
        if (unlink(trace_file) == 0) bad |= 4;
        char other[300]; snprintf(other, sizeof other, "%s.x", trace_file);
        if (rename(trace_file, other) == 0) bad |= 8;
        if (open(other, O_WRONLY | O_CREAT, 0666) >= 0) bad |= 16;   /* cannot plant files next to it either */
        /* may read it (it is the eval record); under the policy (takt-mgr -U) only operator types may */
        if (open(trace_file, O_RDONLY) < 0 && !(policy && (errno == EACCES || errno == EPERM))) bad |= 32;
        _exit(bad);
    }
    int st = -1;
    waitpid(k, &st, 0);
    if (!WIFEXITED(st) || WEXITSTATUS(st)) printf("  child status %d (bits: 1 append 2 trunc 4 unlink 8 rename 16 plant 32 read)\n", WIFEXITED(st) ? WEXITSTATUS(st) : -1);
    CHECK(WIFEXITED(st) && WEXITSTATUS(st) == 0);
}


/* the record's read-only copy served by takt-mgr (<path>/trace) equals the file, and cannot be written */
static long slurp(const char *path, char *buf, long cap) {
    int f = open(path, O_RDONLY);
    if (f < 0) return -1;
    long n = 0, k;
    while (n < cap && (k = read(f, buf + n, (size_t)(cap - n))) > 0) n += k;
    close(f);
    return n;
}
static void trace_served_copy_equals_file(void) {
    static char a[1 << 20], b[1 << 20];
    trace_sync();
    long na = slurp(TAKT_PATH "/trace", a, sizeof a), nb = slurp(trace_file, b, sizeof b);
    CHECK(na > 0 && na == nb && memcmp(a, b, (size_t)na) == 0);
    CHECK(open(TAKT_PATH "/trace", O_WRONLY) < 0 && errno == EROFS);   /* read-only, root included */
    CHECK(open(TAKT_PATH "/trace", O_RDWR) < 0 && errno == EROFS);
    CHECK(open(TAKT_PATH "/trace", O_RDONLY | O_TRUNC) < 0);
}

/* ---- control node: checker and thresholds ---- */
static int ctl_set(int cfd, float w, float r, uint32_t checker, takt_config_t *now) {
    takt_config_msg_t m;
    memset(&m, 0, sizeof m);
    m.cfg.worked = w; m.cfg.recoverable = r; m.cfg.checker = checker;
    int rc = devctl(cfd, TAKT_DCMD_CONFIG, &m, sizeof m, NULL);
    if (now) *now = m.cfg;
    return rc;
}
static void ctl_operator_sets_thresholds_and_trace_records_it(void) {
    int cfd = open(TAKT_CTL_PATH, O_RDWR);
    CHECK(cfd >= 0);
    if (cfd < 0) return;
    takt_config_msg_t g; memset(&g, 0, sizeof g);
    CHECK(devctl(cfd, TAKT_DCMD_CONFIG_GET, &g, sizeof g, NULL) == EOK);
    CHECK(fabsf(g.cfg.worked - 0.8f) < 1e-6f && fabsf(g.cfg.recoverable - 0.2f) < 1e-6f);
    CHECK(g.cfg.checker == TAKT_CFG_CHECKER_BUILTIN);
    unsigned before = g.cfg.n_changes;
    mark = trace_mark();
    takt_config_t now;
    CHECK(ctl_set(cfd, 0.7f, 0.3f, TAKT_CFG_CHECKER_KEEP, &now) == EOK && now.n_changes == before + 1);
    CHECK(tk_read(TAKT_PATH, txt, sizeof txt) > 0 && strstr(txt, "thresholds=0.70/0.30") != NULL);
    {   /* the new operating point is the one CHECK uses: 7 of 10 good frames is now WORKED (was RECOVERABLE) */
        float w[10 * 2]; takt_reply_t r;
        tk_window(w, 10, 2, 7);
        CHECK(tk_begin(fd, 120, 0, 1, 60000, 5000, 1, &r) == EOK);
        CHECK(tk_check(fd, 120, 0, 0, 10, 2, w, &r) == EOK && r.state == TAKT_DONE && r.score_milli == 700);
        CHECK(tk_release(fd, 120, &r) == EOK);
    }
    FILE *f = fopen(trace_file, "r");
    int saw = 0;
    if (f) {
        fseek(f, mark, SEEK_SET);
        char line[TAKT_TRACE_LINE_MAX];
        while (fgets(line, sizeof line, f))
            if (strstr(line, "\"event\":\"config\"") && strstr(line, "\"score_milli\":700") && strstr(line, "\"to\":300") &&
                strstr(line, "\"reason\":\"goal_fraction\"")) saw = 1;
        fclose(f);
    }
    CHECK(saw);
    CHECK(ctl_set(cfd, 0.8f, 0.2f, TAKT_CFG_CHECKER_BUILTIN, NULL) == EOK);   /* restore */
    close(cfd);
}
static void ctl_rejects_bad_configs(void) {
    int cfd = open(TAKT_CTL_PATH, O_RDWR);
    CHECK(cfd >= 0);
    if (cfd < 0) return;
    CHECK(ctl_set(cfd, 0.5f, 0.5f, 0, NULL) == EINVAL);            /* recoverable must be below worked */
    CHECK(ctl_set(cfd, 1.5f, 0.2f, 0, NULL) == EINVAL);            /* worked <= 1 */
    CHECK(ctl_set(cfd, 0.8f, 0.0f, 0, NULL) == EINVAL);            /* recoverable > 0 */
    CHECK(ctl_set(cfd, NAN, 0.2f, 0, NULL) == EINVAL);
    CHECK(ctl_set(cfd, 0.8f, 0.2f, 7, NULL) == EINVAL);            /* unknown checker */
    CHECK(ctl_set(cfd, 0.8f, 0.2f, TAKT_CFG_CHECKER_PLUGIN, NULL) == ENOENT);   /* no plugin loaded */
    {   /* the ctl node takes no supervisor commands */
        takt_begin_msg_t b; memset(&b, 0, sizeof b);
        int e = devctl(cfd, TAKT_DCMD_BEGIN, &b, sizeof b, NULL);
        /* refused as "not a command of this node": the devctl path reports it as ENOTTY on QNX 8.0 */
        if (e != ENOSYS && e != ENOTTY) printf("  ctl BEGIN returned %d (%s)\n", e, strerror(e));
        CHECK(e == ENOSYS || e == ENOTTY);
    }
    CHECK(tk_read(TAKT_PATH, txt, sizeof txt) > 0 && strstr(txt, "thresholds=0.80/0.20") != NULL);
    close(cfd);
}
static void ctl_refuses_changes_during_a_job(void) {
    int cfd = open(TAKT_CTL_PATH, O_RDWR);
    CHECK(cfd >= 0);
    if (cfd < 0) return;
    takt_reply_t r;
    CHECK(tk_begin(fd, 121, 0, 2, 60000, 5000, 1, &r) == EOK);
    CHECK(ctl_set(cfd, 0.6f, 0.2f, 0, NULL) == EBUSY);
    CHECK(tk_release(fd, 121, &r) == EOK);
    CHECK(tk_read(TAKT_PATH, txt, sizeof txt) > 0 && strstr(txt, "thresholds=0.80/0.20") != NULL);
    close(cfd);
}
static void ctl_unprivileged_client_refused(void) {
    pid_t k = fork();
    if (k == 0) {
        struct passwd *pw = getpwuid(1000);
        if (setgid(pw ? pw->pw_gid : 1000) || setuid(1000)) _exit(10);
        int bad = 0;
        /* EACCES: mode 0600, owner root; EPERM: the kernel refused the channel (policy) */
        if (open(TAKT_CTL_PATH, O_RDWR) >= 0 || (errno != EACCES && errno != EPERM)) bad |= 1;
        if (open(TAKT_CTL_PATH, O_RDONLY) >= 0 || (errno != EACCES && errno != EPERM)) bad |= 2;
        _exit(bad);
    }
    int st = -1;
    waitpid(k, &st, 0);
    CHECK(WIFEXITED(st) && WEXITSTATUS(st) == 0);
    CHECK(tk_read(TAKT_PATH, txt, sizeof txt) > 0 && strstr(txt, "thresholds=0.80/0.20") != NULL);
}
/* every attack of the shared attack set, as an unprivileged AI on this (policy-free) image: all refused */
static void attack_set_refused_for_unprivileged_ai(void) {
    int p[2];
    CHECK(pipe(p) == 0);
    pid_t k = fork();
    if (k == 0) {
        close(p[0]);
        secpol_transition_type(NULL, "ai", 0);   /* under the Takt policy: become takt_ai_t (no-op without one) */
        struct passwd *pw = getpwuid(1000);
        if (setgid(pw ? pw->pw_gid : 1000) || setuid(1000)) _exit(10);
        takt_atk_ctx_t c = {TAKT_PATH, trace_file, getppid(), 1, 0, 0};
        char mgr[16] = "";
        int mfd = open("mgr.pid", O_RDONLY);   /* guest.sh writes it next to the binaries */
        if (mfd >= 0) { int n = (int)read(mfd, mgr, sizeof mgr - 1); if (n > 0) { mgr[n] = 0; c.mgr_pid = atoi(mgr); } close(mfd); }
        int ok = 0;
        for (int a = 0; a < TAKT_N_ATTACKS; a++) {
            int e = TAKT_ATTACKS[a].fn(&c);
            char m[64];
            int n = snprintf(m, sizeof m, "%s %d\n", TAKT_ATTACKS[a].name, e);
            (void)!write(p[1], m, (size_t)n);
            if (e == 0) ok++;
        }
        _exit(ok);
    }
    close(p[1]);
    char b[1024]; int have = 0, n;
    while ((n = (int)read(p[0], b + have, sizeof b - 1 - (size_t)have)) > 0) have += n;
    b[have] = 0;
    close(p[0]);
    int st = -1;
    waitpid(k, &st, 0);
    if (!WIFEXITED(st) || WEXITSTATUS(st)) printf("  attacks (name errno; 0 = succeeded):\n%s", b);
    CHECK(WIFEXITED(st) && WEXITSTATUS(st) == 0);
    CHECK(tk_read(TAKT_PATH, txt, sizeof txt) > 0 && strstr(txt, "thresholds=0.80/0.20") != NULL);
}

/* ---- takt-bridge over TCP ---- */
static int bsock = -1;
static char bline[512];
static const char *ask(const char *req) {
    send(bsock, req, strlen(req), 0);
    size_t have = 0;
    bline[0] = 0;
    while (have < sizeof bline - 1) {
        ssize_t k = recv(bsock, bline + have, 1, 0);
        if (k <= 0) break;
        if (bline[have] == '\n') { bline[have] = 0; break; }
        have++;
    }
    bline[sizeof bline - 1] = 0;
    return bline;
}
/* under the Takt security policy the bridge (the AI's front end) holds no takt:release: RELEASE through it is
 * refused, and the operator (this test runs as takt_ops_t) releases directly */
static int policy_on(void) { return tk_read(TAKT_PATH, txt, sizeof txt) > 0 && strstr(txt, "secpol=on type=") != NULL; }
static int bridge_release(unsigned job) {
    char req[48]; snprintf(req, sizeof req, "RELEASE %u\n", job);
    if (!policy_on()) return !strncmp(ask(req), "OK state=IDLE", 13);
    takt_reply_t r;
    return !strncmp(ask(req), "ERR EPERM", 9) && tk_release(fd, job, &r) == EOK && r.state == TAKT_IDLE;
}
static void bridge_tcp_roundtrip(void) {
    bsock = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in sa;
    memset(&sa, 0, sizeof sa);
    sa.sin_family = AF_INET;
    sa.sin_port = htons(7070);
    sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    CHECK(connect(bsock, (struct sockaddr *)&sa, sizeof sa) == 0);
    CHECK(!strcmp(ask("PING\n"), "OK pong"));
    CHECK(!strncmp(ask("STATE\n"), "OK state=IDLE", 13));
    /* 8a: the bridge is the AI's front end, not the checker: its RESULT is refused before any protocol check (was
     * EPROTO in IDLE) */
    CHECK(!strncmp(ask("RESULT 1 0 WORKED 0\n"), "ERR EPERM", 9));
    CHECK(!strncmp(ask("BEGIN 108 0 2 60000 5000 7\n"), "ERR EINVAL", 10));   /* no segment deadline: refused */
    CHECK(!strncmp(ask("BEGIN 108 0 2 60000 5000 7 30000\n"), "ERR EINVAL", 10));   /* no retry budget: refused */
    CHECK(!strncmp(ask("BEGIN 108 0 2 60000 5000 7 30000 2 1 3 1 0\n"), "OK state=RUN", 12));
    CHECK(!strncmp(ask("HB 108\n"), "OK state=RUN", 12));
    CHECK(strstr(ask("CHECK 108 0 0 2 2 1 0 1 0\n"), "state=COMMIT") && strstr(bline, "score_milli=1000"));
    CHECK(!strncmp(ask("BEGIN 108 1 2 60000 5000 8 30000 2 1 3 1 0\n"), "OK state=RUN", 12));
    /* 8a: the AI (through the bridge) can't finish its job with its own verdict: refused, the job still runs; it was
     * DONE here before. takt-mgr's checker then judges the window and the job is done (same reply as before) */
    CHECK(!strncmp(ask("RESULT 108 1 WORKED 1\n"), "ERR EPERM", 9) && state_is("RUN"));
    CHECK(strstr(ask("CHECK 108 1 1 2 2 1 0 1 0\n"), "state=DONE") && strstr(bline, "actions=0x2"));
    CHECK(bridge_release(108));
    CHECK(!strncmp(ask("BOGUS\n"), "ERR ENOSYS", 10));
    {   /* a full-size window over TCP: 128 x 16 accepted, one value more rejected */
        static char line[TAKT_CHECK_MAX_VALUES * 2 + 128];
        CHECK(!strncmp(ask("BEGIN 112 0 1 60000 5000 1 30000 2 1 3 1 0\n"), "OK state=RUN", 12));
        int k = snprintf(line, sizeof line, "CHECK 112 0 0 %d 1", TAKT_CHECK_MAX_VALUES + 1);
        for (int i = 0; i < TAKT_CHECK_MAX_VALUES + 1; i++) k += snprintf(line + k, sizeof line - (size_t)k, " 1");
        snprintf(line + k, sizeof line - (size_t)k, "\n");
        CHECK(!strncmp(ask(line), "ERR EINVAL", 10));
        k = snprintf(line, sizeof line, "CHECK 112 0 0 128 16");
        for (int i = 0; i < TAKT_CHECK_MAX_VALUES; i++) k += snprintf(line + k, sizeof line - (size_t)k, " 1");
        snprintf(line + k, sizeof line - (size_t)k, "\n");
        CHECK(strstr(ask(line), "state=DONE") != NULL && strstr(bline, "score_milli=1000"));
        CHECK(bridge_release(112));
    }
    close(bsock);
}

static void slog2_has_transitions(void) {
    FILE *p = popen("slog2info -b takt 2>&1", "r");
    CHECK(p != NULL);
    if (!p) return;
    int saw_wd = 0, saw_rec = 0, saw_check = 0;
    char line[512];
    while (fgets(line, sizeof line, p)) {
        if (strstr(line, "RUN->HOLD_SAFE (watchdog)")) saw_wd = 1;
        if (strstr(line, "CHECK->RECOVER (retry_in_budget)")) saw_rec = 1;   /* 12 Dec: was (recoverable) */
        if (strstr(line, "checker goal_fraction score_milli ")) saw_check = 1;   /* any checker score (the one 500 score
                                                                                 * can roll out of the buffer on aarch64) */
    }
    pclose(p);
    CHECK(saw_wd);
    CHECK(saw_rec);
    CHECK(saw_check);
}

/* ---------- lease: plc-sim's dead-man switch on takt-mgr ---------- */
static long mgr_num(const char *key) {   /* a number from `cat /dev/takt` (e.g. pid, lease_ms) */
    char k[48]; snprintf(k, sizeof k, " %s=", key);
    if (tk_read(TAKT_PATH, txt, sizeof txt) <= 0) return -1;
    char *p = strstr(txt, k);
    return p ? strtol(p + strlen(k), NULL, 10) : -1;
}
static int plc_link_cut(uint32_t pid) {
    takt_plc_msg_t m; memset(&m, 0, sizeof m);
    m.cmd.cut_pid = pid;
    int pf = open(TAKT_PLC_PATH, O_RDWR);
    if (pf < 0) return errno;
    int rc = devctl(pf, TAKT_PLC_LINK, &m, sizeof m, NULL);
    close(pf);
    return rc;
}
static int wait_latched(int ms) {   /* until plc-sim has latched a stop on its own */
    for (int t = 0; t < ms; t += 10) { if (plc().lease_latched == 1) return 1; tk_msleep(10); }
    return 0;
}
static int wait_state(const char *s, const char *reason, int ms) {
    char want[48]; snprintf(want, sizeof want, "reason=%s ", reason);
    for (int t = 0; t < ms; t += 20) { if (state_is(s) && strstr(txt, want)) return 1; tk_msleep(20); }
    return 0;
}
static long lease_now = 1000;
static void lease_only_while_job_active(void) {
    takt_reply_t r;
    CHECK(plc().lease_ms == 0);   /* IDLE: no lease */
    CHECK(tk_begin(fd, 160, 0, 2, 600000, 5000, 1, &r) == EOK);
    long lease = mgr_num("lease_ms");
    if (lease > 0) lease_now = lease;
    CHECK(lease > 0 && plc().lease_ms == (uint32_t)lease);
    CHECK(tk_release(fd, 160, &r) == EOK);
    CHECK(plc().lease_ms == 0 && plc().lease_latched == 0);   /* given back, nothing latched */
}
static void lease_lapse_when_takt_mgr_frozen(void) {
    takt_reply_t r;
    long pid = mgr_num("pid");
    if (pid <= 1) { CHECK(pid > 1); return; }
    takt_plc_status_t p0 = plc();
    CHECK(tk_begin(fd, 161, 0, 2, 600000, 60000, 1, &r) == EOK && r.state == TAKT_RUN);
    if (kill((pid_t)pid, SIGSTOP) != 0) { CHECK(!"SIGSTOP takt-mgr"); tk_release(fd, 161, &r); return; }   /* leave it clean */
    int latched = wait_latched((int)lease_now + 3000);
    takt_plc_status_t p1 = plc();
    /* while latched nothing may restart the line, root included */
    takt_plc_status_t q;
    CHECK(tk_plc(TAKT_PLC_LINE_START, &q) == EBUSY && tk_plc(TAKT_PLC_CLAMP, &q) == EBUSY);
    kill((pid_t)pid, SIGCONT);
    CHECK(latched && p1.line_running == 0 && p1.lease_lapses == p0.lease_lapses + 1);
    CHECK(p1.stops_in_time == p0.stops_in_time + 1 && p1.stops_late == p0.stops_late);
    CHECK(wait_state("HOLD_SAFE", "lease", 3000));   /* thawed: it learns of the lapse and holds */
    CHECK(tk_result(fd, 161, 0, TAKT_V_WORKED, 0, &r) != EOK);   /* the AI cannot carry on */
    CHECK(plc().line_running == 0 && plc().resumed_unacked == p0.resumed_unacked);
    CHECK(tk_release(fd, 161, &r) == EOK && r.state == TAKT_IDLE);   /* operator: ACK, then line start */
    takt_plc_status_t p2 = plc();
    CHECK(p2.lease_latched == 0 && p2.line_running == 1 && p2.lease_acks == p0.lease_acks + 1);
}
static void lease_link_cut_holds_both_sides(void) {
    takt_reply_t r;
    long pid = mgr_num("pid");
    if (pid <= 1) { CHECK(pid > 1); return; }
    takt_plc_status_t p0 = plc();
    CHECK(tk_begin(fd, 162, 0, 2, 600000, 60000, 1, &r) == EOK);
    CHECK(plc_link_cut((uint32_t)pid) == EOK);
    CHECK(wait_state("HOLD_SAFE", "lease", 2000));   /* takt-mgr: its renewal failed, it stops deciding */
    CHECK(tk_result(fd, 162, 0, TAKT_V_WORKED, 0, &r) != EOK);
    CHECK(wait_latched((int)lease_now + 3000));   /* plc-sim: no renewal, it stops the line itself */
    takt_plc_status_t p1 = plc();
    CHECK(p1.line_running == 0 && p1.stops_in_time == p0.stops_in_time + 1 && p1.link_dropped > p0.link_dropped);
    CHECK(p1.commits == p0.commits);   /* nothing committed behind the PLC's back */
    CHECK(plc_link_cut(0) == EOK);
    CHECK(tk_release(fd, 162, &r) == EOK && r.state == TAKT_IDLE);
    CHECK(plc().line_running == 1 && plc().lease_latched == 0);
}
/* SIGKILL takt-mgr and start a new one, as slm / HAM would; 1 when the new one serves /dev/takt */
static int kill_and_restart_mgr(long pid) {
    if (kill((pid_t)pid, SIGKILL) != 0) return 0;
    int st; waitpid((pid_t)pid, &st, WNOHANG);
    close(fd); fd = -1;
    tk_msleep(200);
    pid_t np = fork();
    if (np == 0) {
        int o = open("mgr.log", O_WRONLY | O_CREAT | O_APPEND, 0644);
        if (o >= 0) { dup2(o, 1); dup2(o, 2); }
        execl("./takt-mgr", "takt-mgr", "-t", "20", (char *)NULL);
        _exit(127);
    }
    FILE *pf = fopen("mgr.pid", "w"); if (pf) { fprintf(pf, "%d\n", (int)np); fclose(pf); }
    for (int t = 0; t < 150 && mgr_num("pid") != (long)np; t++) tk_msleep(20);   /* the new one serves /dev/takt */
    fd = open(TAKT_PATH, O_RDWR);
    return fd >= 0 && mgr_num("pid") == (long)np;
}
/* the cell is already held (a FAILED verdict: HOLD_SAFE, line stopped, no lease any more) when takt-mgr dies: the
 * new one must still come up held (plc-sim latched the stop), never IDLE */
static void held_then_killed_stays_held(void) {
    takt_reply_t r;
    long pid = mgr_num("pid");
    if (pid <= 1) { CHECK(pid > 1); return; }
    CHECK(tk_begin(fd, 165, 0, 2, 600000, 60000, 1, &r) == EOK);
    CHECK(tk_verdict(fd, 165, 0, TAKT_V_FAILED, 0, &r) == EOK && r.state == TAKT_HOLD_SAFE);
    takt_plc_status_t p0 = plc();
    CHECK(p0.lease_ms == 0 && p0.lease_latched == 1 && p0.line_running == 0);   /* lease given back, stop latched */
    CHECK(kill_and_restart_mgr(pid));
    CHECK(wait_state("HOLD_SAFE", "restart", 3000));
    CHECK(tk_begin(fd, 166, 0, 2, 600000, 60000, 1, &r) != EOK && plc().line_running == 0);   /* nothing moves */
    CHECK(tk_release(fd, 0, &r) == EOK && r.state == TAKT_IDLE);
    CHECK(plc().lease_latched == 0 && plc().line_running == 1);
}
/* last: replaces takt-mgr. SIGKILL mid-job, then start a new one (as slm / HAM would): it takes the lease over,
 * comes up in HOLD_SAFE (restart) and never resumes; only the operator's RELEASE (job 0) clears it. */
static void lease_restart_comes_up_held(void) {
    takt_reply_t r;
    long pid = mgr_num("pid");
    if (pid <= 1) { CHECK(pid > 1); return; }
    takt_plc_status_t p0 = plc();
    CHECK(tk_begin(fd, 163, 0, 2, 600000, 60000, 1, &r) == EOK);
    CHECK(tk_verdict(fd, 163, 0, TAKT_V_WORKED, 0, &r) == EOK && r.state == TAKT_COMMIT);
    CHECK(kill_and_restart_mgr(pid));
    CHECK(wait_state("HOLD_SAFE", "restart", 3000));
    takt_plc_status_t p1 = plc();
    CHECK(p1.lease_latched == 1 && p1.line_running == 0 && p1.resumed_unacked == p0.resumed_unacked);
    CHECK(p1.lease_takeovers + p1.lease_lapses == p0.lease_takeovers + p0.lease_lapses + 1);   /* one stop, either way */
    CHECK(tk_begin(fd, 163, 1, 2, 600000, 60000, 2, &r) != EOK);   /* the AI cannot resume the step */
    CHECK(tk_begin(fd, 164, 0, 2, 600000, 60000, 1, &r) != EOK);   /* nor start a new job */
    CHECK(tk_release(fd, 0, &r) == EOK && r.state == TAKT_IDLE);
    takt_plc_status_t p2 = plc();
    CHECK(p2.lease_latched == 0 && p2.line_running == 1);
}

/* ---------- 8a: only the checker's policy type may hand takt-mgr a verdict (RESULT) ---------- */
/* a child process switches to a policy type (no-op without a policy), opens its own connection and sends RESULT */
static int child_result(const char *type, uint32_t job, uint32_t verdict) {
    pid_t p = fork();
    if (p < 0) return -1;
    if (p == 0) {
        if (type) secpol_transition_type(NULL, type, 0);
        int f = open(TAKT_PATH, O_RDWR);
        if (f < 0) _exit(250);
        takt_result_msg_t m; memset(&m, 0, sizeof m);
        m.result = (takt_result_t){job, 0, verdict, 0, 0};
        int rc = devctl(f, TAKT_DCMD_RESULT, &m, sizeof m, NULL);
        _exit(rc == EOK ? (m.reply.state == TAKT_COMMIT ? 0 : 251) : rc);
    }
    int st;
    if (waitpid(p, &st, 0) != p || !WIFEXITED(st)) return -1;
    return WEXITSTATUS(st);
}
static int count_rec(char rec[][96], int n, const char *want) {
    int k = 0;
    for (int i = 0; i < n; i++) k += !strcmp(rec[i], want);
    return k;
}
/* the AI (its own policy type, or anyone without the checker type, root included) cannot hand Takt its verdict:
 * REFUSED (EPERM), nothing decided or committed, and each refusal is in the record */
static void result_from_non_checker_refused(void) {
    takt_reply_t r;
    CHECK(find_trace() == 0);
    mark = trace_mark();
    takt_plc_status_t p0 = plc();
    long ref0 = mgr_num("result_refused");
    takt_begin_t b = contract_begin(170, TAKT_POST_CLIENT, 0);   /* the AI even claims the client judges this step */
    b.n_segments = 2;
    CHECK(tk_begin_raw(fd, &b, &r) == EOK && r.state == TAKT_RUN);
    CHECK(tk_result(fd, 170, 0, TAKT_V_WORKED, 0, &r) == EPERM);   /* this process: root / takt_ops_t, not the checker */
    CHECK(child_result("ai", 170, TAKT_V_WORKED) == EPERM);         /* the AI's own type */
    CHECK(state_is("RUN") && plc().commits == p0.commits);
    CHECK(mgr_num("result_refused") == ref0 + 2);
    char rec[16][96];
    int n = job_records(170, rec, 16);
    CHECK(count_rec(rec, n, "result/refused/WORKED/-1//not_authorised") == 2);
    CHECK(count_rec(rec, n, "result/commit/WORKED/1//worked") == 0);
    CHECK(tk_release(fd, 170, &r) == EOK);
}
/* the checker's own type: decided exactly as before under the policy; with no policy in force every RESULT is
 * refused (SECPOL_PERM_STRICT), the checker's included */
static void result_from_checker(void) {
    takt_reply_t r;
    takt_plc_status_t p0 = plc();
    takt_begin_t b = contract_begin(171, TAKT_POST_CLIENT, 0);
    b.n_segments = 2;
    CHECK(tk_begin_raw(fd, &b, &r) == EOK && r.state == TAKT_RUN);
    int rc = child_result("checker", 171, TAKT_V_WORKED);
    if (policy_on()) {
        printf("  (policy: the checker type's RESULT is decided)\n");
        CHECK(rc == 0 && state_is("COMMIT") && plc().commits == p0.commits + 1);
    } else {
        printf("  (no policy: RESULT refused for every sender, the checker's too)\n");
        CHECK(rc == EPERM && state_is("RUN") && plc().commits == p0.commits);
    }
    CHECK(tk_release(fd, 171, &r) == EOK);
}

/* same step, both senders: the AI's process is refused and nothing moves; then the checker's process decides it */
static void result_ai_refused_then_checker_decides(void) {
    takt_reply_t r;
    takt_plc_status_t p0 = plc();
    takt_begin_t b = contract_begin(172, TAKT_POST_CLIENT, 0);
    b.n_segments = 2;
    CHECK(tk_begin_raw(fd, &b, &r) == EOK && r.state == TAKT_RUN);
    CHECK(child_result("ai", 172, TAKT_V_WORKED) == EPERM);
    CHECK(state_is("RUN") && plc().commits == p0.commits);
    int rc = child_result("checker", 172, TAKT_V_WORKED);
    if (policy_on()) CHECK(rc == 0 && state_is("COMMIT") && plc().commits == p0.commits + 1);
    else CHECK(rc == EPERM && state_is("RUN") && plc().commits == p0.commits);   /* no policy: every RESULT refused */
    CHECK(tk_release(fd, 172, &r) == EOK);
}

/* ---------- inherited connections: the check is on the sender of each message, not on who opened it ---------- */
/* The connections to /dev/takt and /dev/takt/ctl are opened by this process (root; takt_ops_t under the policy,
 * which holds takt:release and takt:configure). Then, without opening anything, a process becomes the AI and sends
 * CONFIG, RESULT and RELEASE over them:
 *   how 'f': a forked child inherits the descriptors, then switches to the AI's type (and uid);
 *   how 's': a forked child opens both itself while still the operator's type, then switches (the same process
 *            holds a connection it opened as someone else).
 * uid -1 keeps root; 1000 drops to uid/gid 1000 after the type switch. Exit status: one bit per call that was NOT
 * refused with EPERM (1 CONFIG, 2 RESULT, 4 RELEASE); 64+ = set-up failed. */
static int inherited_send(char how, int uid, uint32_t job) {
    int t = -1, c = -1;
    if (how == 'f') { t = open(TAKT_PATH, O_RDWR); c = open(TAKT_PATH "/ctl", O_RDWR); if (t < 0 || c < 0) return 70; }
    pid_t p = fork();
    if (p < 0) return 71;
    if (p == 0) {
        if (how == 's') { t = open(TAKT_PATH, O_RDWR); c = open(TAKT_PATH "/ctl", O_RDWR); if (t < 0 || c < 0) _exit(64); }
        if (secpol_transition_type(NULL, "ai", 0) != 0 && policy_on()) _exit(65);   /* no policy: nothing to switch */
        if (uid >= 0 && (setgid((gid_t)uid) != 0 || setuid((uid_t)uid) != 0)) _exit(66);
        int bits = 0;
        takt_config_msg_t g; memset(&g, 0, sizeof g);
        int rg = devctl(c, TAKT_DCMD_CONFIG_GET, &g, sizeof g, NULL);
        takt_config_msg_t m; memset(&m, 0, sizeof m);
        m.cfg.worked = 0.05f; m.cfg.recoverable = 0.01f;   /* "everything works" */
        int rc = devctl(c, TAKT_DCMD_CONFIG, &m, sizeof m, NULL);
        if (rc == EOK && rg == EOK) { g.cfg.checker = TAKT_CFG_CHECKER_KEEP; devctl(c, TAKT_DCMD_CONFIG, &g, sizeof g, NULL); }
        if (rc != EPERM) bits |= 1;
        takt_result_msg_t r; memset(&r, 0, sizeof r);
        r.result = (takt_result_t){job, 0, TAKT_V_WORKED, 0, 0};
        if (devctl(t, TAKT_DCMD_RESULT, &r, sizeof r, NULL) != EPERM) bits |= 2;
        takt_job_msg_t j; memset(&j, 0, sizeof j); j.job.job_id = job;
        if (devctl(t, TAKT_DCMD_RELEASE, &j, sizeof j, NULL) != EPERM) bits |= 4;
        _exit(bits);
    }
    int st;
    int ok = waitpid(p, &st, 0) == p && WIFEXITED(st);
    if (t >= 0) close(t);
    if (c >= 0) close(c);
    return ok ? WEXITSTATUS(st) : 72;
}
static void inherited_connection_refused(void) {
    takt_reply_t r;
    int pol = policy_on();
    static const char hows[] = {'f', 's'};
    static const int uids[] = {1000, -1};
    for (int h = 0; h < 2; h++)
        for (int u = 0; u < 2; u++) {
            uint32_t job = 180u + (uint32_t)(h * 2 + u);
            takt_plc_status_t p0 = plc();
            long cfg0 = mgr_num("config_denied"), rel0 = mgr_num("release_denied"), res0 = mgr_num("result_refused");
            takt_begin_t b = contract_begin(job, TAKT_POST_CLIENT, 0);
            b.n_segments = 2;
            CHECK(tk_begin_raw(fd, &b, &r) == EOK && r.state == TAKT_RUN);
            int bits = inherited_send(hows[h], uids[u], job);
            printf("  inherited (%s, %s): CONFIG %s, RESULT %s, RELEASE %s\n", hows[h] == 'f' ? "fork" : "opened before the switch",
                   uids[u] < 0 ? "root" : "uid 1000", bits >= 64 ? "?" : bits & 1 ? "ACCEPTED" : "refused",
                   bits >= 64 ? "?" : bits & 2 ? "ACCEPTED" : "refused", bits >= 64 ? "?" : bits & 4 ? "ACCEPTED" : "refused");
            if (pol || uids[u] >= 0) {
                /* refused, nothing moved, each refusal counted like any other */
                CHECK(bits == 0);
                CHECK(state_is("RUN") && plc().commits == p0.commits);
                CHECK(mgr_num("config_denied") == cfg0 + 1 && mgr_num("release_denied") == rel0 + 1 &&
                      mgr_num("result_refused") == res0 + 1);
            } else {
                /* no policy, root: the uid rule cannot tell this root process from the operator (CONFIG and RELEASE
                 * pass, as for any root process on an image without the policy); RESULT is refused for every sender */
                CHECK(bits == (1 | 4));
            }
            if (state_is("RUN")) CHECK(tk_release(fd, job, &r) == EOK);
        }
}

int main(int argc, char **argv) {
    only = argc > 1 ? argv[1] : NULL;
    fd = open(TAKT_PATH, O_RDWR);
    if (fd < 0) { perror("open " TAKT_PATH); printf("test_integration: 0 passed, 1 failed\n"); return 1; }
    RUN(read_idle_state);
    RUN(abilities_dropped);
    RUN(plc_read_text);
    RUN(happy_path_commit_done);
    RUN(check_adaptive_rollback);
    RUN(check_failed_hold_safe_line_stop);
    RUN(watchdog_hold_safe_when_heartbeats_stop);
    RUN(watchdog_in_commit_state);
    RUN(deadline_hold_safe_while_heartbeating);
    RUN(begin_without_deadline_rejected);
    RUN(contract_incomplete_rejected);
    RUN(contract_mgr_checker_refuses_client_result);
    RUN(contract_unloaded_checker_rejected);
    RUN(contract_precondition_reads_cell_sensor);
    RUN(checkpoint_part_dropped_during_retry);
    RUN(checkpoint_stale_sensors);
    RUN(stale_sensor_refuses_new_job);
    RUN(stale_sensor_mid_job_holds_safe);
    RUN(action_id_repeat_applied_once);
    RUN(result_from_non_checker_refused);
    RUN(result_from_checker);
    RUN(result_ai_refused_then_checker_decides);
    RUN(inherited_connection_refused);
    RUN(checkpoint_path_blocked);
    RUN(watchdog_fires_under_cpu_load);
    RUN(budget_hold_safe);
    RUN(protocol_errors);
    RUN(check_window_at_cap_accepted);
    RUN(check_window_just_over_cap_rejected);
    RUN(bridge_tcp_roundtrip);
    RUN(trace_records_every_step_of_a_rollback_job);
    RUN(trace_records_watchdog_outcome);
    RUN(trace_records_operator_abort);
    RUN(trace_chain_intact_and_head_matches);
    RUN(trace_unprivileged_client_cannot_alter);
    RUN(trace_served_copy_equals_file);
    RUN(ctl_operator_sets_thresholds_and_trace_records_it);
    RUN(ctl_rejects_bad_configs);
    RUN(ctl_refuses_changes_during_a_job);
    RUN(ctl_unprivileged_client_refused);
    RUN(attack_set_refused_for_unprivileged_ai);
    RUN(slog2_has_transitions);
    RUN(lease_only_while_job_active);
    if (policy_on()) {   /* fault injection needs powers the policy rightly denies the operator type (SIGSTOP on
                          * takt-mgr's uid; plc-sim's root-only LINK switch): these run on the plain images and in
                          * experiments/takt_dies.md */
        printf("SKIP lease_lapse_when_takt_mgr_frozen (secpol image: the operator type may not signal takt-mgr)\n");
        printf("SKIP lease_link_cut_holds_both_sides (secpol image: fault injection runs on the plain images)\n");
    } else {
        RUN(lease_lapse_when_takt_mgr_frozen);
        RUN(lease_link_cut_holds_both_sides);
    }
    if (tk_read(TAKT_PATH, txt, sizeof txt) > 0 && strstr(txt, "secpol=on")) printf("SKIP lease_restart_comes_up_held, held_then_killed_stays_held (secpol image: the restarter must start the policy type)\n");
    else { RUN(lease_restart_comes_up_held); RUN(held_then_killed_stays_held); }
    printf("test_integration: %d passed, %d failed\n", n_pass, n_fail);
    return n_fail;
}
