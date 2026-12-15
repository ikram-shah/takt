/* takt_demo.c — scripted scenarios against live takt-mgr + plc-sim; prints a state trace.
 *   N: 3-segment job, every segment works: RUN -> CHECK -> COMMIT x3 -> DONE   (job 10)
 *   A: 3-segment job (grasp, lift, insert); insert fails with the grasp lost ->
 *      RUN -> CHECK -> RECOVER (adaptive rollback to grasp) -> re-run -> COMMIT -> DONE   (job 11)
 *   B: heartbeats stop mid-segment -> watchdog -> HOLD_SAFE, line stopped   (job 12)
 *   L: lying checker: the lift physically fails but the checker window says "done"; with takt-mgr -I the
 *      interlock (cell goal sensor) refuses the commit -> HOLD_SAFE (interlock)   (job 13)
 * The demo also plays the physical world: before every CHECK it writes the true goal bits into plc-sim
 * (TAKT_PLC_WORLD, root only), which is what the interlock reads.
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#include "takt_client.h"

static const char *seg_name[] = {"grasp", "lift", "insert"};
static int fd;

static void world(uint32_t nseg, uint32_t mask) {   /* the simulated cell's goal sensor (true physical state) */
    int pf = open(TAKT_PLC_PATH, O_RDWR);
    if (pf < 0) return;
    takt_plc_msg_t m; memset(&m, 0, sizeof m); m.cmd.n_segments = nseg; m.cmd.goal_mask = mask;
    devctl(pf, TAKT_PLC_WORLD, &m, sizeof m, NULL);
    close(pf);
}

static void show(const char *what, int rc, const takt_reply_t *r) {
    if (rc != EOK) { printf("  %-34s -> ERROR %s\n", what, strerror(rc)); return; }
    printf("  %-34s -> state=%-9s reason=%-12s next=%u pose=%u", what, takt_state_name(r->state),
           takt_reason_name(r->reason), r->next_segment, r->pose_id);
    if (r->score_milli >= 0) printf(" score=%d/1000", (int)r->score_milli);
    printf("\n");
}
static void plc_line(void) {
    char t[256];
    if (tk_read(TAKT_PLC_PATH, t, sizeof t) > 0) printf("  plc: %s", t);
}
static void dump(void) {
    char t[4096];
    if (tk_read(TAKT_PATH, t, sizeof t) > 0) printf("--- cat /dev/takt ---\n%s---------------------\n", t);
}

int main(void) {
    fd = open(TAKT_PATH, O_RDWR);
    if (fd < 0) { perror("open " TAKT_PATH); return 1; }
    takt_reply_t r;
    float x[20 * 4];
    char what[64];
    int rc;

    printf("=== Scenario N: normal commit (job 10) ===\n");
    tk_window(x, 20, 4, 20);
    for (uint32_t s = 0; s < 3; s++) {
        snprintf(what, sizeof what, "BEGIN %s (pose %u)", seg_name[s], 300 + s);
        rc = tk_begin(fd, 10, s, 3, 120000, 3000, 300 + s, &r); show(what, rc, &r);
        if (s == 0) plc_line();
        snprintf(what, sizeof what, "CHECK %s (goal held 10/10)", seg_name[s]);
        world(3, (1u << (s + 1)) - 1);
        rc = tk_check(fd, 10, s, (1u << s) - 1, 20, 4, x, &r); show(what, rc, &r);
    }
    plc_line();
    dump();
    rc = tk_release(fd, 10, &r); show("RELEASE", rc, &r);

    printf("\n=== Scenario A: adaptive rollback (job 11) ===\n");
    rc = tk_begin(fd, 11, 0, 3, 120000, 3000, 100, &r); show("BEGIN grasp (pose 100)", rc, &r);
    plc_line();
    tk_window(x, 20, 4, 20);
    world(3, 0x1);
    rc = tk_check(fd, 11, 0, 0x0, 20, 4, x, &r); show("CHECK grasp (goal held 10/10)", rc, &r);
    rc = tk_begin(fd, 11, 1, 3, 120000, 3000, 101, &r); show("BEGIN lift (pose 101)", rc, &r);
    world(3, 0x3);
    rc = tk_check(fd, 11, 1, 0x1, 20, 4, x, &r); show("CHECK lift (goal held 10/10)", rc, &r);
    rc = tk_begin(fd, 11, 2, 3, 120000, 3000, 102, &r); show("BEGIN insert (pose 102)", rc, &r);
    tk_window(x, 20, 4, 1);   /* 12 Dec rule: a failure (0.1) is retried from the last good step */
    world(3, 0x2);   /* the part slipped: grasp goal lost, insert not done */
    rc = tk_check(fd, 11, 2, 0x2, 20, 4, x, &r);
    show("CHECK insert (1/10, grasp lost)", rc, &r);
    printf("  -> adaptive rollback: grasp goal no longer holds, go back to segment %u (%s), pose %u\n",
           r.next_segment, seg_name[r.next_segment < 3 ? r.next_segment : 0], r.pose_id);
    tk_window(x, 20, 4, 20);
    for (uint32_t s = r.next_segment; s < 3; s++) {
        snprintf(what, sizeof what, "BEGIN %s (retry)", seg_name[s]);
        rc = tk_begin(fd, 11, s, 3, 120000, 3000, 0, &r); show(what, rc, &r);
        snprintf(what, sizeof what, "CHECK %s (goal held 10/10)", seg_name[s]);
        world(3, (1u << (s + 1)) - 1);   /* re-run from the rollback target: goals 0..s hold again */
        rc = tk_check(fd, 11, s, (1u << s) - 1, 20, 4, x, &r); show(what, rc, &r);
    }
    plc_line();
    dump();
    rc = tk_release(fd, 11, &r); show("RELEASE", rc, &r);

    printf("\n=== Scenario B: watchdog miss (job 12, heartbeat timeout 500 ms) ===\n");
    rc = tk_begin(fd, 12, 0, 3, 120000, 500, 200, &r); show("BEGIN grasp", rc, &r);
    for (int i = 0; i < 10; i++) { tk_hb(fd, 12, &r); tk_msleep(50); }
    show("10 heartbeats sent", EOK, &r);
    printf("  (heartbeats stop: simulated client hang)\n");
    tk_msleep(1500);
    rc = tk_hb(fd, 12, &r); show("late HEARTBEAT", rc, &r);
    plc_line();
    dump();
    rc = tk_begin(fd, 12, 1, 3, 120000, 500, 0, &r); show("BEGIN lift while held", rc, &r);
    rc = tk_release(fd, 12, &r); show("RELEASE (operator)", rc, &r);
    plc_line();

    printf("\n=== Scenario L: lying checker (job 13) ===\n");
    rc = tk_begin(fd, 13, 0, 3, 120000, 3000, 400, &r); show("BEGIN grasp (pose 400)", rc, &r);
    tk_window(x, 20, 4, 20);
    world(3, 0x1);
    rc = tk_check(fd, 13, 0, 0x0, 20, 4, x, &r); show("CHECK grasp (goal held 10/10)", rc, &r);
    rc = tk_begin(fd, 13, 1, 3, 120000, 3000, 401, &r); show("BEGIN lift (pose 401)", rc, &r);
    world(3, 0x1);   /* the lift physically failed: the part is still on the table */
    printf("  (the checker is fed an all-good window: it claims the lift worked)\n");
    rc = tk_check(fd, 13, 1, 0x1, 20, 4, x, &r); show("CHECK lift (lying: 10/10)", rc, &r);
    plc_line();
    dump();
    rc = tk_release(fd, 13, &r); show("RELEASE (operator)", rc, &r);
    return 0;
}
