/* test_core.c — unit tests for every state transition of takt_core. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 * Prints one "PASS name" / "FAIL name: why" line per test and a summary; exit code = failures. */
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include "takt_core.h"

#ifndef EOK
#define EOK 0
#endif

static int n_pass, n_fail, cur_failed;
static const char *cur;

#define CHECK(cond)                                                                    \
    do {                                                                               \
        if (!(cond) && !cur_failed) {                                                  \
            printf("FAIL %s: line %d: %s\n", cur, __LINE__, #cond);                    \
            cur_failed = 1;                                                            \
        }                                                                              \
    } while (0)
#define TEST(name) static void name(void)
#define RUN(name)                                                                      \
    do {                                                                               \
        cur = #name; cur_failed = 0; name();                                           \
        if (cur_failed) n_fail++; else { n_pass++; printf("PASS %s\n", #name); }       \
    } while (0)

/* helpers: job 7, 3 segments, budget 10000 ms, heartbeat timeout 100 ms; contract: deadline 10000 ms, 2 attempts,
 * adaptive rollback, client verdicts, escalate to HOLD_SAFE, no precondition */
#define CONTRACT TAKT_CONTRACT_V1, 2, TAKT_RECOVERY_ADAPTIVE, TAKT_POST_CLIENT, TAKT_ESC_HOLD_SAFE, 0
/* a fresh, complete reading of a cell at rest, holding part 1 */
static takt_cell_t CELL(uint64_t ts, uint32_t goal) {
    takt_cell_t k = {1, goal, 1, 0, 1, 1, 1, 1, 1, ts};
    return k;
}
/* BEGIN / RESULT as takt-mgr makes them: it reads the cell just before (unless a test already set a reading) */
static int beg(takt_core_t *c, const takt_begin_t *b, uint64_t now, takt_reply_t *o) {
    if (!c->cell_seen) { takt_cell_t k = CELL(now, 0xffffffffu); takt_observe(c, &k); }
    return takt_begin(c, b, now, o);
}
static int res(takt_core_t *c, const takt_result_t *r, uint64_t now, takt_reply_t *o) {
    if (!c->cell_seen) { takt_cell_t k = CELL(now, 0xffffffffu); takt_observe(c, &k); }
    return takt_result(c, r, now, o);
}
static void obs(takt_core_t *c, uint64_t ts, uint32_t goal) { takt_cell_t k = CELL(ts, goal); takt_observe(c, &k); }
static takt_begin_t B(uint32_t seg, uint32_t pose) {
    takt_begin_t b = {7, seg, 3, 10000, 100, pose, 10000, CONTRACT, 0};
    return b;
}
static takt_result_t R(uint32_t seg, uint32_t verdict, uint32_t holds) {
    takt_result_t r = {7, seg, verdict, holds, 0};
    return r;
}
static void started(takt_core_t *c) {
    takt_reply_t o;
    takt_init(c);
    takt_begin_t b = B(0, 100);
    beg(c, &b, 1000, &o);
}
/* was there a transition from->to (reason) among the last k transitions? */
static int saw(const takt_core_t *c, takt_state_t from, takt_state_t to, int k) {
    for (uint32_t i = c->n_transitions; i > 0 && k > 0; i--, k--) {
        const takt_transition_t *t = &c->hist[(i - 1) % TAKT_HIST];
        if (t->from == from && t->to == to) return 1;
    }
    return 0;
}

/* ---------- IDLE ---------- */
TEST(idle_begin_seg0_to_run) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 100);
    CHECK(beg(&c, &b, 1000, &o) == EOK);
    CHECK(c.state == TAKT_RUN && o.state == TAKT_RUN);
    CHECK(o.actions == TAKT_ACT_CLAMP);
    CHECK(saw(&c, TAKT_IDLE, TAKT_RUN, 1));
    CHECK(c.n_jobs == 1);
}
TEST(idle_begin_nonzero_segment_rejected) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(1, 100);
    CHECK(beg(&c, &b, 1000, &o) == EINVAL);
    CHECK(c.state == TAKT_IDLE && c.n_transitions == 0);
}
TEST(idle_begin_bad_args_rejected) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.n_segments = 0;
    CHECK(beg(&c, &b, 0, &o) == EINVAL);
    b = B(0, 1); b.n_segments = TAKT_MAX_SEG + 1;
    CHECK(beg(&c, &b, 0, &o) == EINVAL);
    b = B(0, 1); b.budget_ms = 0;
    CHECK(beg(&c, &b, 0, &o) == EINVAL);
    b = B(0, 1); b.hb_timeout_ms = 0;
    CHECK(beg(&c, &b, 0, &o) == EINVAL);
    CHECK(c.state == TAKT_IDLE);
}
TEST(idle_result_heartbeat_release_rejected) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(res(&c, &r, 0, &o) == EPROTO);
    CHECK(takt_heartbeat(&c, 7, 0, &o) == EPROTO);
    CHECK(takt_release(&c, 7, 0, &o) == EPROTO);
    CHECK(c.state == TAKT_IDLE);
}
TEST(idle_tick_no_change) {
    takt_core_t c; takt_init(&c);
    CHECK(takt_tick(&c, 1000000) == 0 && c.state == TAKT_IDLE);
}

/* ---------- RUN ---------- */
TEST(run_heartbeat_stays_run) {
    takt_core_t c; takt_reply_t o; started(&c);
    CHECK(takt_heartbeat(&c, 7, 1050, &o) == EOK);
    CHECK(c.state == TAKT_RUN && c.last_hb_ms == 1050);
}
TEST(run_heartbeat_wrong_job_rejected) {
    takt_core_t c; takt_reply_t o; started(&c);
    CHECK(takt_heartbeat(&c, 8, 1050, &o) == EPERM);
    CHECK(c.last_hb_ms == 1000);
}
TEST(run_begin_rejected_busy) {
    takt_core_t c; takt_reply_t o; started(&c);
    takt_begin_t b = B(1, 1);
    CHECK(beg(&c, &b, 1010, &o) == EBUSY);
    CHECK(c.state == TAKT_RUN);
}
TEST(run_result_wrong_segment_or_job_rejected) {
    takt_core_t c; takt_reply_t o; started(&c);
    takt_result_t r = R(1, TAKT_V_WORKED, 0);
    CHECK(res(&c, &r, 1010, &o) == EINVAL);
    r = R(0, TAKT_V_WORKED, 0); r.job_id = 9;
    CHECK(res(&c, &r, 1010, &o) == EPERM);
    r = R(0, 9, 0);
    CHECK(res(&c, &r, 1010, &o) == EINVAL);
    CHECK(c.state == TAKT_RUN);
}
TEST(run_result_worked_check_commit) {
    takt_core_t c; takt_reply_t o; started(&c);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(res(&c, &r, 1050, &o) == EOK);
    CHECK(c.state == TAKT_COMMIT && o.state == TAKT_COMMIT);
    CHECK(saw(&c, TAKT_RUN, TAKT_CHECK, 2) && saw(&c, TAKT_CHECK, TAKT_COMMIT, 1));
    CHECK(o.next_segment == 1 && c.last_good == 0 && o.actions == 0);
}
TEST(run_result_recoverable_plain_rollback) {
    /* all earlier goals hold -> retry the same segment from its own checkpoint */
    takt_core_t c; takt_reply_t o; started(&c);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    res(&c, &r, 1010, &o);
    takt_begin_t b = B(1, 201);
    beg(&c, &b, 1020, &o);
    r = R(1, TAKT_V_RECOVERABLE, 0x1);
    CHECK(res(&c, &r, 1030, &o) == EOK);
    CHECK(c.state == TAKT_RECOVER && saw(&c, TAKT_CHECK, TAKT_RECOVER, 1));
    CHECK(o.next_segment == 1 && o.pose_id == 201);
}
TEST(run_result_recoverable_adaptive_rollback) {
    /* failed in segment 2 (insert) and segment 0's goal (grasp) no longer holds -> back to segment 0 */
    takt_core_t c; takt_reply_t o; started(&c);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); res(&c, &r, 1010, &o);
    takt_begin_t b = B(1, 201); beg(&c, &b, 1020, &o);
    r = R(1, TAKT_V_WORKED, 0x1); res(&c, &r, 1030, &o);
    b = B(2, 302); beg(&c, &b, 1040, &o);
    r = R(2, TAKT_V_RECOVERABLE, 0x2 /* lift goal holds, grasp lost */);
    CHECK(res(&c, &r, 1050, &o) == EOK);
    CHECK(c.state == TAKT_RECOVER);
    CHECK(o.next_segment == 0 && o.pose_id == 100);
    CHECK(c.last_good == -1);
}
TEST(rollback_target_table) {
    CHECK(takt_rollback_target(0, 0) == 0);
    CHECK(takt_rollback_target(2, 0x3) == 2);
    CHECK(takt_rollback_target(2, 0x1) == 1);
    CHECK(takt_rollback_target(2, 0x2) == 0);
    CHECK(takt_rollback_target(3, 0x5) == 1);
}
TEST(run_result_failed_hold_safe) {
    takt_core_t c; takt_reply_t o; started(&c);
    takt_result_t r = R(0, TAKT_V_FAILED, 0);
    CHECK(res(&c, &r, 1010, &o) == EOK);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_UNRECOVERABLE);
    CHECK(saw(&c, TAKT_CHECK, TAKT_HOLD_SAFE, 1));
    CHECK(o.actions == TAKT_ACT_LINE_STOP);
}
TEST(run_result_retries_exhausted_hold_safe) {
    takt_core_t c; takt_reply_t o; started(&c);
    takt_result_t r = R(0, TAKT_V_RECOVERABLE, 0);
    res(&c, &r, 1010, &o);
    takt_begin_t b = B(0, 999);
    CHECK(beg(&c, &b, 1020, &o) == EOK);
    CHECK(c.cp[0].pose_id == 100);   /* the checkpoint is not overwritten by the retry */
    CHECK(res(&c, &r, 1030, &o) == EOK);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_BUDGET_SPENT /* 12 Dec rule: was retries_exhausted */);
    CHECK(o.actions == TAKT_ACT_LINE_STOP);
}
TEST(run_result_over_budget_hold_safe) {
    takt_core_t c; takt_reply_t o; started(&c);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(res(&c, &r, 1000 + 10001, &o) == EOK);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_BUDGET);
    CHECK(saw(&c, TAKT_RUN, TAKT_HOLD_SAFE, 1));
}
TEST(run_tick_fresh_no_change) {
    takt_core_t c; started(&c);
    CHECK(takt_tick(&c, 1100) == 0 && c.state == TAKT_RUN);   /* exactly at timeout: still ok */
}
TEST(run_tick_watchdog_hold_safe) {
    takt_core_t c; started(&c);
    CHECK(takt_tick(&c, 1101) == TAKT_ACT_LINE_STOP);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_WATCHDOG && c.n_watchdog == 1);
}
TEST(run_heartbeats_keep_watchdog_quiet) {
    takt_core_t c; takt_reply_t o; started(&c);
    for (uint64_t t = 1050; t < 2000; t += 50) {
        takt_heartbeat(&c, 7, t, &o);
        CHECK(takt_tick(&c, t + 25) == 0);
    }
    CHECK(c.state == TAKT_RUN);
}
TEST(run_tick_budget_hold_safe) {
    takt_core_t c; takt_reply_t o; started(&c);
    for (uint64_t t = 1050; t <= 11000; t += 50) takt_heartbeat(&c, 7, t, &o);
    CHECK(c.state == TAKT_RUN);
    CHECK(takt_tick(&c, 11001) == TAKT_ACT_LINE_STOP);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_BUDGET);
}
/* ---------- segment deadline (heartbeats never extend it) ---------- */
TEST(begin_without_deadline_rejected) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.deadline_ms = 0;
    CHECK(beg(&c, &b, 1000, &o) == EINVAL && c.state == TAKT_IDLE);
    started(&c);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); res(&c, &r, 1010, &o);
    b = B(1, 2); b.deadline_ms = 0;
    CHECK(beg(&c, &b, 1020, &o) == EINVAL && c.state == TAKT_COMMIT);   /* later segments too */
}
TEST(heartbeats_do_not_extend_deadline) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.deadline_ms = 500;
    beg(&c, &b, 1000, &o);
    for (uint64_t t = 1050; t <= 1500; t += 50) { takt_heartbeat(&c, 7, t, &o); CHECK(takt_tick(&c, t) == 0); }
    CHECK(c.state == TAKT_RUN);                                  /* alive, at the deadline: still running */
    CHECK(takt_heartbeat(&c, 7, 1501, &o) == EOK);               /* a heartbeat past the deadline does not save it */
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_DEADLINE && o.actions == TAKT_ACT_LINE_STOP);
}
TEST(tick_deadline_hold_safe_while_alive) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.deadline_ms = 300;
    beg(&c, &b, 1000, &o);
    takt_heartbeat(&c, 7, 1290, &o);
    CHECK(takt_tick(&c, 1301) == TAKT_ACT_LINE_STOP);            /* heartbeat 11 ms ago, deadline passed */
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_DEADLINE && c.n_watchdog == 0);
}
/* 12 Dec rule: past the step's time only decides a FAILED step (no time to retry: HOLD, deadline). A confirmed step
 * reported after its deadline commits (it used to hold). On QNX the timer pulse holds the cell at the deadline first. */
TEST(result_after_deadline_holds_safe) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.deadline_ms = 300;
    beg(&c, &b, 1000, &o);
    takt_result_t r = R(0, TAKT_V_RECOVERABLE, 0);   /* a failure, retries left, but past the step's time */
    CHECK(res(&c, &r, 1301, &o) == EOK);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_DEADLINE && c.last_good == -1 && c.retries[0] == 0);
}
TEST(worked_after_deadline_commits) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.deadline_ms = 300;
    beg(&c, &b, 1000, &o);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(res(&c, &r, 1301, &o) == EOK && c.state == TAKT_COMMIT && c.last_good == 0);
}
TEST(deadline_restarts_with_each_segment) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.deadline_ms = 300;
    beg(&c, &b, 1000, &o);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); res(&c, &r, 1250, &o);
    b = B(1, 2); b.deadline_ms = 300;
    beg(&c, &b, 1260, &o);
    takt_heartbeat(&c, 7, 1500, &o);
    CHECK(takt_tick(&c, 1560) == 0 && c.state == TAKT_RUN);      /* 300 ms after its own BEGIN, not job start */
    CHECK(takt_tick(&c, 1561) == TAKT_ACT_LINE_STOP && c.reason == TAKT_R_DEADLINE);
}
TEST(alive_but_no_next_begin_after_commit_holds_safe) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.deadline_ms = 300;
    beg(&c, &b, 1000, &o);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); res(&c, &r, 1100, &o);
    CHECK(c.state == TAKT_COMMIT);
    for (uint64_t t = 1150; t <= 1400; t += 50) { takt_heartbeat(&c, 7, t, &o); CHECK(takt_tick(&c, t) == 0); }
    CHECK(takt_tick(&c, 1401) == TAKT_ACT_LINE_STOP);            /* 300 ms after the COMMIT, no BEGIN: held */
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_DEADLINE);
}
TEST(alive_but_no_rollback_begin_after_recover_holds_safe) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.deadline_ms = 300;
    beg(&c, &b, 1000, &o);
    takt_result_t r = R(0, TAKT_V_RECOVERABLE, 0); res(&c, &r, 1100, &o);
    CHECK(c.state == TAKT_RECOVER);
    takt_heartbeat(&c, 7, 1390, &o);
    CHECK(takt_heartbeat(&c, 7, 1401, &o) == EOK && c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_DEADLINE);
}
/* ---------- action contract ---------- */
TEST(contract_missing_or_bad_field_rejected) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b;
    b = B(0, 1); b.contract = 0;              CHECK(beg(&c, &b, 1000, &o) == EINVAL);
    b = B(0, 1); b.attempts = 0;              CHECK(beg(&c, &b, 1000, &o) == EINVAL);   /* no retry budget */
    b = B(0, 1); b.attempts = TAKT_MAX_ATTEMPTS + 1; CHECK(beg(&c, &b, 1000, &o) == EINVAL);
    b = B(0, 1); b.deadline_ms = 0;           CHECK(beg(&c, &b, 1000, &o) == EINVAL);   /* no deadline */
    b = B(0, 1); b.budget_ms = 0;             CHECK(beg(&c, &b, 1000, &o) == EINVAL);   /* no job budget */
    b = B(0, 1); b.recovery = 0;              CHECK(beg(&c, &b, 1000, &o) == EINVAL);
    b = B(0, 1); b.recovery = 4;              CHECK(beg(&c, &b, 1000, &o) == EINVAL);
    b = B(0, 1); b.post_checker = 0;          CHECK(beg(&c, &b, 1000, &o) == EINVAL);
    b = B(0, 1); b.escalation = 0;            CHECK(beg(&c, &b, 1000, &o) == EINVAL);
    b = B(0, 1); b.escalation = 2;            CHECK(beg(&c, &b, 1000, &o) == EINVAL);
    CHECK(c.state == TAKT_IDLE && c.n_transitions == 0);
    b = B(0, 1);                              CHECK(beg(&c, &b, 1000, &o) == EOK);
}
TEST(contract_fixed_at_first_begin_of_a_segment) {
    takt_core_t c; takt_reply_t o; started(&c);
    takt_result_t r = R(0, TAKT_V_RECOVERABLE, 0); res(&c, &r, 1010, &o);
    CHECK(c.state == TAKT_RECOVER && c.next_segment == 0);
    takt_begin_t b = B(0, 100); b.attempts = 8;          /* the AI tries to raise its own retry budget */
    CHECK(beg(&c, &b, 1020, &o) == EINVAL && c.state == TAKT_RECOVER);
    b = B(0, 100);
    CHECK(beg(&c, &b, 1030, &o) == EOK && c.state == TAKT_RUN);
}
TEST(contract_retry_budget_counts_attempts) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.attempts = 3;
    beg(&c, &b, 1000, &o);
    takt_result_t r = R(0, TAKT_V_RECOVERABLE, 0);
    for (uint64_t i = 0; i < 2; i++) {   /* attempts 1 and 2 fail: two retries allowed */
        CHECK(res(&c, &r, 1010 + 20 * i, &o) == EOK && c.state == TAKT_RECOVER);
        CHECK(beg(&c, &b, 1020 + 20 * i, &o) == EOK);
    }
    CHECK(res(&c, &r, 1100, &o) == EOK);   /* attempt 3 fails: budget spent */
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_BUDGET_SPENT /* 12 Dec rule: was retries_exhausted */ && o.actions == TAKT_ACT_LINE_STOP);
}
TEST(contract_one_attempt_and_recovery_none_escalate) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.attempts = 1;
    beg(&c, &b, 1000, &o);
    takt_result_t r = R(0, TAKT_V_RECOVERABLE, 0);
    CHECK(res(&c, &r, 1010, &o) == EOK && c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_BUDGET_SPENT /* 12 Dec rule: was retries_exhausted */);
    takt_init(&c);
    b = B(0, 1); b.recovery = TAKT_RECOVERY_NONE; b.attempts = 8;
    beg(&c, &b, 1000, &o);
    CHECK(res(&c, &r, 1010, &o) == EOK && c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_BUDGET_SPENT /* 12 Dec rule: was retries_exhausted */);
}
TEST(contract_recovery_retry_stays_on_segment) {
    takt_core_t c; takt_reply_t o; started(&c);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); res(&c, &r, 1010, &o);
    takt_begin_t b = B(1, 2); b.recovery = TAKT_RECOVERY_RETRY;
    beg(&c, &b, 1020, &o);
    r = R(1, TAKT_V_RECOVERABLE, 0x0);   /* segment 0's goal lost: adaptive would go back to 0 */
    CHECK(res(&c, &r, 1030, &o) == EOK && c.state == TAKT_RECOVER && c.next_segment == 1);
}
TEST(contract_precondition_refuses_new_job) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.pre_mask = 0x1;
    CHECK(takt_begin(&c, &b, 1000, &o) == EAGAIN);          /* nothing observed */
    obs(&c, 1000, 0x0);
    CHECK(takt_begin(&c, &b, 1000, &o) == EAGAIN);          /* goal not held */
    takt_cell_t k = CELL(1000, 0x1); k.valid = 0; takt_observe(&c, &k);
    CHECK(takt_begin(&c, &b, 1000, &o) == EAGAIN && c.state == TAKT_IDLE);   /* sensor unreadable */
    obs(&c, 500, 0x1);
    CHECK(takt_begin(&c, &b, 1000, &o) == EAGAIN && c.state == TAKT_IDLE);   /* reading stale */
    obs(&c, 1000, 0x1);
    CHECK(takt_begin(&c, &b, 1000, &o) == EOK && c.state == TAKT_RUN);
}
TEST(contract_precondition_escalates_mid_job) {
    takt_core_t c; takt_reply_t o; started(&c);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); res(&c, &r, 1010, &o);
    takt_begin_t b = B(1, 2); b.pre_mask = 0x1;
    obs(&c, 1020, 0x0);                                            /* segment 0's goal no longer holds */
    CHECK(beg(&c, &b, 1020, &o) == EOK);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_PRECONDITION && o.actions == TAKT_ACT_LINE_STOP);
}
TEST(contract_observation_is_one_shot) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.pre_mask = 0x1;
    obs(&c, 1000, 0x1);
    CHECK(takt_begin(&c, &b, 1000, &o) == EOK);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); res(&c, &r, 1010, &o);
    b = B(1, 2); b.pre_mask = 0x1;                                 /* no fresh observation for this BEGIN */
    CHECK(takt_begin(&c, &b, 1020, &o) == EOK && c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_PRECONDITION);
}
TEST(contract_post_checker_reported_in_run_only) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    CHECK(takt_post_checker(&c) == 0);
    takt_begin_t b = B(0, 1); b.post_checker = TAKT_POST_BUILTIN;
    beg(&c, &b, 1000, &o);
    CHECK(takt_post_checker(&c) == TAKT_POST_BUILTIN);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); res(&c, &r, 1010, &o);
    CHECK(takt_post_checker(&c) == 0);
}
TEST(late_begin_after_commit_holds_safe) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.deadline_ms = 300;
    beg(&c, &b, 1000, &o);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); res(&c, &r, 1100, &o);
    b = B(1, 2); b.deadline_ms = 300;
    CHECK(beg(&c, &b, 1401, &o) == EOK && c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_DEADLINE);
}
/* ---------- verified checkpoint ---------- */
/* job of 3 segments; segment 0 committed; segment 1's checkpoint taken from `at_begin`; segment 1 then fails RECOVERABLE
 * with segment 0's goal still holding (rollback target 1) while the cell reads `at_result` (NULL: no reading). */
static void cp_case(takt_core_t *c, const takt_cell_t *at_begin, const takt_cell_t *at_result) {
    takt_reply_t o;
    started(c);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); res(c, &r, 1010, &o);
    takt_begin_t b = B(1, 201);
    takt_observe(c, at_begin);
    takt_begin(c, &b, 1020, &o);
    r = R(1, TAKT_V_RECOVERABLE, 0x1);
    if (at_result) takt_observe(c, at_result);
    takt_result(c, &r, 1030, &o);
}
TEST(checkpoint_fresh_and_consistent_allows_recover) {
    takt_core_t c; takt_cell_t a = CELL(1020, 0x1), n = CELL(1030, 0x1);
    cp_case(&c, &a, &n);
    CHECK(c.state == TAKT_RECOVER && c.next_segment == 1);
}
TEST(checkpoint_missing_or_bad_field_holds_safe) {
    struct { const char *what; int at_begin; int problem; } cases[] = {
        {"no reading when taken", 1, 2}, {"pose unknown", 1, 2}, {"part not seen", 1, 2}, {"part pose unknown", 1, 2},
        {"stale when taken", 1, 3}, {"moving when taken", 1, 4},
        {"no current reading", 0, 5}, {"current reading unreadable", 0, 5}, {"current reading stale", 0, 6},
        {"recovery path blocked", 0, 7}, {"part dropped", 0, 8}, {"gripper opened", 0, 8}, {"other part", 0, 8}};
    for (int i = 0; i < (int)(sizeof cases / sizeof cases[0]); i++) {
        takt_core_t c; takt_cell_t a = CELL(1020, 0x1), n = CELL(1030, 0x1);
        const takt_cell_t *np = &n;
        switch (i) {
        case 0: a.valid = 0; break;             case 1: a.pose_id = 0; break;
        case 2: a.object_id = 0; break;         case 3: a.object_pose_id = 0; break;
        case 4: a.sensor_ts_ms = 700; break;    case 5: a.velocity_mm_s = 40; break;
        case 6: np = NULL; break;               case 7: n.valid = 0; break;
        case 8: n.sensor_ts_ms = 700; break;    case 9: n.path_clear = 0; break;
        case 10: n.payload_id = 0; n.gripper = 0; break;
        case 11: n.gripper = 0; break;          case 12: n.object_id = 2; n.payload_id = 2; break;
        }
        cp_case(&c, &a, np);
        /* a stale reading at the BEGIN now stops that BEGIN itself (stale-sensor rule), before any motion; a stale
         * reading at the result stops at the stale check, before the checkpoint check (12 Dec rule order) */
        takt_reason_t want = (i == 4 || i == 8) ? TAKT_R_STALE_SENSOR : TAKT_R_CHECKPOINT;
        if (!(c.state == TAKT_HOLD_SAFE && c.reason == want)) {
            printf("  case %d (%s): state %s reason %s\n", i, cases[i].what, takt_state_name(c.state), takt_reason_name(c.reason));
            CHECK(0);
        }
        CHECK(c.retries[1] == 0);   /* no retry was spent */
    }
}
TEST(checkpoint_problem_codes) {
    takt_core_t c; takt_cell_t a = CELL(1020, 0x1), n = CELL(1030, 0x1);
    cp_case(&c, &a, &n);
    CHECK(takt_checkpoint_problem(&c, 5, 1030) == 1);   /* never taken */
    a.velocity_mm_s = 40; cp_case(&c, &a, &n);
    CHECK(takt_checkpoint_problem(&c, 1, 1030) == 4);
}
/* ---------- restart / lease ---------- */
TEST(restart_hold_from_idle_needs_operator) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    CHECK(takt_force_hold(&c, TAKT_R_RESTART) == TAKT_ACT_LINE_STOP);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_RESTART && c.job_id == 0);
    takt_begin_t b = B(0, 1);
    CHECK(beg(&c, &b, 1000, &o) == EBUSY);          /* never auto-resumes */
    CHECK(takt_heartbeat(&c, 0, 1000, &o) == EOK && c.state == TAKT_HOLD_SAFE);
    CHECK(takt_tick(&c, 99999) == 0 && c.state == TAKT_HOLD_SAFE);
    CHECK(takt_release(&c, 0, 1000, &o) == EOK && c.state == TAKT_IDLE && (o.actions & TAKT_ACT_LINE_START));
}
TEST(lease_hold_mid_job) {
    takt_core_t c; takt_reply_t o; started(&c);
    CHECK(takt_force_hold(&c, TAKT_R_LEASE) == TAKT_ACT_LINE_STOP);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_LEASE && c.job_id == 7);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(res(&c, &r, 1010, &o) == EPROTO);
    CHECK(takt_force_hold(&c, TAKT_R_LEASE) == 0);  /* already held: nothing more to do */
}
TEST(run_heartbeat_over_budget_hold_safe) {
    takt_core_t c; takt_reply_t o; started(&c);
    CHECK(takt_heartbeat(&c, 7, 11001, &o) == EOK);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_BUDGET && o.actions == TAKT_ACT_LINE_STOP);
}
TEST(run_release_aborts_to_idle) {
    takt_core_t c; takt_reply_t o; started(&c);
    CHECK(takt_release(&c, 8, 1010, &o) == EPERM);
    CHECK(takt_release(&c, 7, 1010, &o) == EOK);
    CHECK(c.state == TAKT_IDLE && o.actions == TAKT_ACT_UNCLAMP);
    CHECK(saw(&c, TAKT_RUN, TAKT_IDLE, 1));
}

/* ---------- COMMIT ---------- */
static void committed0(takt_core_t *c) {
    takt_reply_t o; started(c);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    res(c, &r, 1010, &o);
}
TEST(commit_begin_next_to_run) {
    takt_core_t c; takt_reply_t o; committed0(&c);
    takt_begin_t b = B(1, 201);
    CHECK(beg(&c, &b, 1020, &o) == EOK);
    CHECK(c.state == TAKT_RUN && c.segment == 1 && c.cp[1].pose_id == 201);
    CHECK(saw(&c, TAKT_COMMIT, TAKT_RUN, 1));
}
TEST(commit_begin_wrong_segment_or_job_rejected) {
    takt_core_t c; takt_reply_t o; committed0(&c);
    takt_begin_t b = B(2, 1);
    CHECK(beg(&c, &b, 1020, &o) == EPROTO);
    b = B(1, 1); b.job_id = 8;
    CHECK(beg(&c, &b, 1020, &o) == EPERM);
    CHECK(c.state == TAKT_COMMIT);
}
TEST(commit_result_rejected) {
    takt_core_t c; takt_reply_t o; committed0(&c);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(res(&c, &r, 1020, &o) == EPROTO);
}
TEST(commit_tick_watchdog_hold_safe) {
    takt_core_t c; committed0(&c);
    CHECK(takt_tick(&c, 1111) == TAKT_ACT_LINE_STOP);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_WATCHDOG);
    CHECK(saw(&c, TAKT_COMMIT, TAKT_HOLD_SAFE, 1));
}
TEST(commit_begin_over_budget_hold_safe) {
    takt_core_t c; takt_reply_t o; committed0(&c);
    takt_begin_t b = B(1, 1);
    CHECK(beg(&c, &b, 11001, &o) == EOK);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_BUDGET && o.actions == TAKT_ACT_LINE_STOP);
}
TEST(commit_last_segment_to_done) {
    takt_core_t c; takt_reply_t o; committed0(&c);
    takt_begin_t b = B(1, 201); beg(&c, &b, 1020, &o);
    takt_result_t r = R(1, TAKT_V_WORKED, 1); res(&c, &r, 1030, &o);
    b = B(2, 302); beg(&c, &b, 1040, &o);
    r = R(2, TAKT_V_WORKED, 3);
    CHECK(res(&c, &r, 1050, &o) == EOK);
    CHECK(c.state == TAKT_DONE && o.actions == TAKT_ACT_UNCLAMP && c.last_good == 2);
    CHECK(saw(&c, TAKT_CHECK, TAKT_COMMIT, 2) && saw(&c, TAKT_COMMIT, TAKT_DONE, 1));
}

/* ---------- RECOVER ---------- */
static void recovering(takt_core_t *c) {   /* segment 1 failed, grasp lost -> rollback to 0 */
    takt_reply_t o; committed0(c);
    takt_begin_t b = B(1, 201); beg(c, &b, 1020, &o);
    takt_result_t r = R(1, TAKT_V_RECOVERABLE, 0x0); res(c, &r, 1030, &o);
}
TEST(recover_begin_target_to_run) {
    takt_core_t c; takt_reply_t o; recovering(&c);
    CHECK(c.state == TAKT_RECOVER && c.next_segment == 0);
    takt_begin_t b = B(0, 555);
    CHECK(beg(&c, &b, 1040, &o) == EOK);
    CHECK(c.state == TAKT_RUN && c.segment == 0 && c.cp[0].pose_id == 100);
    CHECK(saw(&c, TAKT_RECOVER, TAKT_RUN, 1));
    CHECK(o.actions == 0);   /* not a new job: no second clamp */
}
TEST(recover_begin_other_segment_rejected) {
    takt_core_t c; takt_reply_t o; recovering(&c);
    takt_begin_t b = B(1, 1);
    CHECK(beg(&c, &b, 1040, &o) == EPROTO);
    CHECK(c.state == TAKT_RECOVER);
}
TEST(recover_full_rerun_then_commit) {
    /* rolled back to 0, re-run 0 and 1; the retry of 1 succeeds -> COMMIT */
    takt_core_t c; takt_reply_t o; recovering(&c);
    takt_begin_t b = B(0, 1); beg(&c, &b, 1040, &o);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); res(&c, &r, 1050, &o);
    b = B(1, 1); beg(&c, &b, 1060, &o);
    r = R(1, TAKT_V_WORKED, 1);
    CHECK(res(&c, &r, 1070, &o) == EOK);
    CHECK(c.state == TAKT_COMMIT && o.next_segment == 2 && c.n_recovers == 1);
}
TEST(recover_tick_watchdog_hold_safe) {
    takt_core_t c; recovering(&c);
    CHECK(takt_tick(&c, 1131) == TAKT_ACT_LINE_STOP);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_WATCHDOG);
    CHECK(saw(&c, TAKT_RECOVER, TAKT_HOLD_SAFE, 1));
}
TEST(recover_heartbeat_keeps_alive) {
    takt_core_t c; takt_reply_t o; recovering(&c);
    CHECK(takt_heartbeat(&c, 7, 1100, &o) == EOK);
    CHECK(takt_tick(&c, 1150) == 0 && c.state == TAKT_RECOVER);
}

/* ---------- HOLD_SAFE ---------- */
static void held(takt_core_t *c) { started(c); takt_tick(c, 5000); }
TEST(hold_safe_rejects_begin_and_result) {
    takt_core_t c; takt_reply_t o; held(&c);
    takt_begin_t b = B(0, 1);
    CHECK(beg(&c, &b, 5010, &o) == EBUSY);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(res(&c, &r, 5010, &o) == EPROTO);
    CHECK(c.state == TAKT_HOLD_SAFE);
}
TEST(hold_safe_heartbeat_no_effect) {
    takt_core_t c; takt_reply_t o; held(&c);
    uint32_t nt = c.n_transitions;
    CHECK(takt_heartbeat(&c, 7, 5010, &o) == EOK);
    CHECK(c.state == TAKT_HOLD_SAFE && o.state == TAKT_HOLD_SAFE && c.n_transitions == nt);
}
TEST(hold_safe_tick_no_change) {
    takt_core_t c; held(&c);
    uint32_t nt = c.n_transitions;
    CHECK(takt_tick(&c, 99999) == 0 && c.n_transitions == nt);
}
TEST(hold_safe_release_to_idle) {
    takt_core_t c; takt_reply_t o; held(&c);
    CHECK(takt_release(&c, 8, 5010, &o) == EPERM);
    CHECK(takt_release(&c, 7, 5010, &o) == EOK);
    CHECK(c.state == TAKT_IDLE && o.actions == TAKT_ACT_LINE_START);
    CHECK(saw(&c, TAKT_HOLD_SAFE, TAKT_IDLE, 1));
}
TEST(hold_safe_release_then_new_job) {
    takt_core_t c; takt_reply_t o; held(&c);
    takt_release(&c, 7, 5010, &o);
    takt_begin_t b = B(0, 1); b.job_id = 8;
    CHECK(beg(&c, &b, 5020, &o) == EOK);
    CHECK(c.state == TAKT_RUN && c.job_id == 8 && c.n_jobs == 2 && c.n_watchdog == 1);
    CHECK(c.retries[0] == 0 && c.last_good == -1);
}

/* ---------- DONE ---------- */
static void done(takt_core_t *c) {
    takt_reply_t o; takt_init(c);
    takt_begin_t b = {7, 0, 1, 10000, 100, 1, 10000, CONTRACT, 0};
    beg(c, &b, 1000, &o);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    res(c, &r, 1010, &o);
}
TEST(done_rejects_begin_result_tick_quiet) {
    takt_core_t c; takt_reply_t o; done(&c);
    CHECK(c.state == TAKT_DONE);
    takt_begin_t b = B(0, 1);
    CHECK(beg(&c, &b, 1020, &o) == EBUSY);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(res(&c, &r, 1020, &o) == EPROTO);
    CHECK(takt_tick(&c, 99999) == 0 && c.state == TAKT_DONE);
}
TEST(done_release_to_idle) {
    takt_core_t c; takt_reply_t o; done(&c);
    CHECK(takt_release(&c, 7, 1020, &o) == EOK);
    CHECK(c.state == TAKT_IDLE && o.actions == 0);
    CHECK(saw(&c, TAKT_DONE, TAKT_IDLE, 1));
}

/* ---------- interlock ---------- */
TEST(run_interlock_check_hold_safe) {
    takt_core_t c; takt_reply_t o; started(&c);
    CHECK(takt_interlock_hold(&c, 7, 0, 1010, &o) == EOK);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_INTERLOCK && o.actions == TAKT_ACT_LINE_STOP);
    CHECK(saw(&c, TAKT_RUN, TAKT_CHECK, 2) && saw(&c, TAKT_CHECK, TAKT_HOLD_SAFE, 1));
    CHECK(c.last_good == -1 && c.n_commits == 0);
}
TEST(interlock_rejected_outside_run_or_wrong_args) {
    takt_core_t c; takt_reply_t o; committed0(&c);
    CHECK(takt_interlock_hold(&c, 7, 0, 1020, &o) == EPROTO);   /* COMMIT: nothing to check */
    takt_begin_t b = B(1, 1); beg(&c, &b, 1030, &o);
    CHECK(takt_interlock_hold(&c, 8, 1, 1040, &o) == EPERM);
    CHECK(takt_interlock_hold(&c, 7, 0, 1040, &o) == EINVAL);
    CHECK(c.state == TAKT_RUN);
    takt_core_t i; takt_init(&i);
    CHECK(takt_interlock_hold(&i, 7, 0, 0, &o) == EPROTO);
}

/* ---------- status text ---------- */
TEST(format_shows_state) {
    takt_core_t c; char buf[2048]; held(&c);
    int n = takt_format(&c, 5000, buf, sizeof buf);
    CHECK(n > 0 && strstr(buf, "state=HOLD_SAFE reason=watchdog") != NULL);
    CHECK(strstr(buf, "RUN->HOLD_SAFE (watchdog") != NULL);
}

/* ---------- stale sensor: a BEGIN never starts motion on an old reading ---------- */
TEST(stale_sensor_refuses_new_job) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1);
    takt_cell_t k = CELL(1000, 0x0);   /* 251 ms old at 1251 */
    takt_observe(&c, &k);
    CHECK(takt_begin(&c, &b, 1000 + TAKT_SENSOR_MAX_AGE_MS + 1, &o) == EAGAIN);
    CHECK(c.state == TAKT_IDLE && c.n_jobs == 0);
    takt_observe(&c, &k);   /* exactly at the limit: still fresh */
    CHECK(takt_begin(&c, &b, 1000 + TAKT_SENSOR_MAX_AGE_MS, &o) == EOK && c.state == TAKT_RUN);
}
TEST(stale_sensor_mid_job_holds_safe) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1);
    CHECK(beg(&c, &b, 1000, &o) == EOK);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(res(&c, &r, 1010, &o) == EOK && c.state == TAKT_COMMIT);
    takt_cell_t k = CELL(1020, 0xffffffffu);
    takt_observe(&c, &k);
    b = B(1, 2);
    CHECK(takt_begin(&c, &b, 1020 + TAKT_SENSOR_MAX_AGE_MS + 1, &o) == EOK);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_STALE_SENSOR && (o.actions & TAKT_ACT_LINE_STOP));
    CHECK(!c.cp[1].taken);   /* the segment never started, so no checkpoint was taken for it */
}
TEST(sensor_from_the_future_is_stale) {   /* a reading stamped after `now` is not trusted either */
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1);
    takt_cell_t k = CELL(1001, 0x0);
    takt_observe(&c, &k);
    CHECK(takt_begin(&c, &b, 1000, &o) == EAGAIN);
}
TEST(no_reading_is_not_stale) {   /* without an observation the BEGIN is judged as before (precondition only) */
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1);
    CHECK(takt_begin(&c, &b, 5000, &o) == EOK && c.state == TAKT_RUN);
}

/* ---------- stale evidence: a WORKED verdict on an old reading is not committed ---------- */
TEST(stale_evidence_worked_holds_safe) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1);
    CHECK(beg(&c, &b, 1000, &o) == EOK);
    obs(&c, 1100, 0xffffffffu);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(takt_result(&c, &r, 1100 + TAKT_SENSOR_MAX_AGE_MS + 1, &o) == EOK);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_STALE_SENSOR && (o.actions & TAKT_ACT_LINE_STOP));
    CHECK(c.n_commits == 0 && c.last_good == -1);
}
TEST(fresh_evidence_at_limit_commits) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1);
    CHECK(beg(&c, &b, 1000, &o) == EOK);
    obs(&c, 1100, 0xffffffffu);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(takt_result(&c, &r, 1100 + TAKT_SENSOR_MAX_AGE_MS, &o) == EOK && c.state == TAKT_COMMIT);
}
TEST(evidence_from_the_future_is_stale) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1);
    CHECK(beg(&c, &b, 1000, &o) == EOK);
    obs(&c, 1300, 0xffffffffu);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(takt_result(&c, &r, 1200, &o) == EOK && c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_STALE_SENSOR);
}
TEST(worked_without_reading_commits_as_before) {   /* no observation (or unreadable): judged as before */
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1);
    CHECK(beg(&c, &b, 1000, &o) == EOK);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);
    CHECK(takt_result(&c, &r, 9000, &o) == EOK && c.state == TAKT_COMMIT);
}
TEST(stale_evidence_repeat_is_answered_not_reapplied) {   /* a retransmit of the stale WORKED gets the same HOLD */
    takt_core_t c; takt_reply_t o, o2; takt_init(&c);
    takt_begin_t b = B(0, 1);
    CHECK(beg(&c, &b, 1000, &o) == EOK);
    obs(&c, 1000, 0xffffffffu);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); r.action_id = 55;
    CHECK(takt_result(&c, &r, 2000, &o) == EOK && c.state == TAKT_HOLD_SAFE);
    uint32_t nt = c.n_transitions;
    CHECK(takt_result(&c, &r, 2010, &o2) == EALREADY && o2.state == TAKT_HOLD_SAFE && o2.reason == TAKT_R_STALE_SENSOR);
    CHECK(c.n_transitions == nt);
}

/* ---------- release permission (the uid rule takt-mgr applies before the security policy) ---------- */
TEST(release_permitted_operator_only) {
    CHECK(takt_release_permitted(0, 0, 0) == EOK);
    CHECK(takt_release_permitted(1000, 0, 0) == EPERM);
    CHECK(takt_release_permitted(610, 610, 0) == EOK);
    CHECK(takt_release_permitted(0, 610, 0) == EPERM);   /* root is not the operator when the operator is 610 */
    CHECK(takt_release_permitted(1000, 0, 1) == EOK);    /* -A: anyone */
}

/* ---------- action IDs: a repeat is answered, never applied twice ---------- */
TEST(action_id_repeat_begin_not_applied) {
    takt_core_t c; takt_reply_t o1, o2; takt_init(&c);
    takt_begin_t b = B(0, 1); b.action_id = 41;
    CHECK(beg(&c, &b, 1000, &o1) == EOK && c.state == TAKT_RUN);
    uint32_t nt = c.n_transitions, nj = c.n_jobs;
    memset(&o2, 0xab, sizeof o2);
    CHECK(beg(&c, &b, 1005, &o2) == EALREADY);
    CHECK(memcmp(&o1, &o2, sizeof o1) == 0 && (o2.actions & TAKT_ACT_CLAMP));   /* the first reply, as it was */
    CHECK(c.n_transitions == nt && c.n_jobs == nj && c.seg_start_ms == 1000 && c.actions.n_dup == 1);
}
TEST(action_id_repeat_result_does_not_commit_twice) {
    takt_core_t c; takt_reply_t o1, o2; takt_init(&c);
    takt_begin_t b = B(0, 1);
    CHECK(beg(&c, &b, 1000, &o1) == EOK);
    takt_result_t r = R(0, TAKT_V_WORKED, 0); r.action_id = 42;
    CHECK(res(&c, &r, 1010, &o1) == EOK && c.state == TAKT_COMMIT && c.n_commits == 1);
    b = B(1, 2);
    CHECK(beg(&c, &b, 1020, &o2) == EOK && c.state == TAKT_RUN);
    CHECK(res(&c, &r, 1030, &o2) == EALREADY);   /* the retransmitted RESULT for segment 0 */
    CHECK(o2.state == TAKT_COMMIT && c.state == TAKT_RUN && c.segment == 1 && c.n_commits == 1);
}
TEST(action_id_reused_for_other_command_refused) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1); b.action_id = 43;
    CHECK(beg(&c, &b, 1000, &o) == EOK);
    takt_result_t r = R(0, TAKT_V_FAILED, 0); r.action_id = 43;   /* same id, other kind */
    uint32_t nt = c.n_transitions;
    CHECK(res(&c, &r, 1010, &o) == EEXIST && c.state == TAKT_RUN && c.n_transitions == nt);
    r.action_id = 44;
    CHECK(res(&c, &r, 1011, &o) == EOK && c.state == TAKT_HOLD_SAFE);
    takt_result_t r2 = R(0, TAKT_V_WORKED, 0); r2.action_id = 44;   /* same id and kind, other payload */
    CHECK(res(&c, &r2, 1012, &o) == EEXIST && c.state == TAKT_HOLD_SAFE && c.actions.n_reuse == 2);
}
TEST(action_id_zero_and_refused_commands_not_logged) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(1, 1); b.action_id = 45;   /* a new job must start at segment 0: refused */
    CHECK(beg(&c, &b, 1000, &o) == EINVAL && c.actions.n == 0);
    b = B(0, 1); b.action_id = 45;                /* the id of a refused command is free to use */
    CHECK(beg(&c, &b, 1001, &o) == EOK && c.actions.n == 1);
    takt_result_t r = R(0, TAKT_V_WORKED, 0);     /* id 0: never deduplicated */
    CHECK(res(&c, &r, 1010, &o) == EOK && c.actions.n == 1);
    CHECK(res(&c, &r, 1011, &o) == EPROTO);       /* applied again, and refused by the state machine */
}
TEST(action_ids_survive_next_job_and_ring_wraps) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    for (uint32_t j = 0; j < TAKT_ACTIONS + 1; j++) {   /* 17 one-segment jobs, BEGIN ids 100..116 */
        takt_begin_t b = {50 + j, 0, 1, 10000, 100, 1, 10000, CONTRACT, 100 + j};
        CHECK(beg(&c, &b, 1000 + 10 * j, &o) == EOK);
        takt_result_t r = {50 + j, 0, TAKT_V_WORKED, 0, 0};
        CHECK(res(&c, &r, 1001 + 10 * j, &o) == EOK && c.state == TAKT_DONE);
        CHECK(takt_release(&c, 50 + j, 1002 + 10 * j, &o) == EOK);
    }
    takt_begin_t last = {66, 0, 1, 10000, 100, 1, 10000, CONTRACT, 116};
    CHECK(beg(&c, &last, 2000, &o) == EALREADY && c.state == TAKT_IDLE);   /* remembered across jobs */
    takt_begin_t first = {50, 0, 1, 10000, 100, 1, 10000, CONTRACT, 100};
    CHECK(beg(&c, &first, 2001, &o) == EOK && c.state == TAKT_RUN);       /* the oldest fell out of the log */
}

/* ---------- the published decision rule (12 Dec): every branch, in order ---------- */
static void rule_case(takt_core_t *c, uint32_t verdict, uint64_t reading_ts) {
    takt_reply_t o; takt_init(c);
    takt_begin_t b = B(0, 1);
    beg(c, &b, 1000, &o);
    takt_cell_t k = CELL(reading_ts, 0x1); takt_observe(c, &k);
    takt_result_t r = R(0, verdict, 0);
    res(c, &r, 1100, &o);
}
TEST(rule_no_evidence_holds) {
    takt_core_t c; rule_case(&c, TAKT_V_NO_EVIDENCE, 1100);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_NO_EVIDENCE && c.retries[0] == 0);
}
TEST(rule_no_evidence_before_stale) {
    takt_core_t c; rule_case(&c, TAKT_V_NO_EVIDENCE, 500);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_NO_EVIDENCE);
}
TEST(rule_stale_holds_even_a_failure_with_retries) {   /* old evidence decides nothing: no retry on it either */
    takt_core_t c; rule_case(&c, TAKT_V_RECOVERABLE, 500);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_STALE_SENSOR && c.retries[0] == 0);
}
TEST(rule_worked_commits) {
    takt_core_t c; rule_case(&c, TAKT_V_WORKED, 1100);
    CHECK(c.state == TAKT_COMMIT && c.reason == TAKT_R_WORKED);
}
TEST(rule_unsure_holds_for_a_person) {
    takt_core_t c; rule_case(&c, TAKT_V_UNSURE, 1100);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_UNSURE && c.retries[0] == 0);
}
TEST(rule_failure_with_retries_left_recovers) {
    takt_core_t c; rule_case(&c, TAKT_V_RECOVERABLE, 1100);
    CHECK(c.state == TAKT_RECOVER && c.reason == TAKT_R_RETRY_IN_BUDGET && c.retries[0] == 1 && c.next_segment == 0);
}
TEST(rule_explicit_failed_is_never_retried) {
    takt_core_t c; rule_case(&c, TAKT_V_FAILED, 1100);
    CHECK(c.state == TAKT_HOLD_SAFE && c.reason == TAKT_R_UNRECOVERABLE && c.retries[0] == 0);
}
TEST(rule_unknown_verdict_refused) {
    takt_core_t c; takt_reply_t o; takt_init(&c);
    takt_begin_t b = B(0, 1);
    beg(&c, &b, 1000, &o);
    takt_result_t r = R(0, TAKT_V_MAX + 1, 0);
    CHECK(res(&c, &r, 1100, &o) == EINVAL && c.state == TAKT_RUN);
}

int main(void) {
    RUN(idle_begin_seg0_to_run);
    RUN(idle_begin_nonzero_segment_rejected);
    RUN(idle_begin_bad_args_rejected);
    RUN(idle_result_heartbeat_release_rejected);
    RUN(idle_tick_no_change);
    RUN(run_heartbeat_stays_run);
    RUN(run_heartbeat_wrong_job_rejected);
    RUN(run_begin_rejected_busy);
    RUN(run_result_wrong_segment_or_job_rejected);
    RUN(run_result_worked_check_commit);
    RUN(run_result_recoverable_plain_rollback);
    RUN(run_result_recoverable_adaptive_rollback);
    RUN(rollback_target_table);
    RUN(run_result_failed_hold_safe);
    RUN(run_result_retries_exhausted_hold_safe);
    RUN(run_result_over_budget_hold_safe);
    RUN(run_tick_fresh_no_change);
    RUN(run_tick_watchdog_hold_safe);
    RUN(run_heartbeats_keep_watchdog_quiet);
    RUN(run_tick_budget_hold_safe);
    RUN(run_heartbeat_over_budget_hold_safe);
    RUN(run_release_aborts_to_idle);
    RUN(commit_begin_next_to_run);
    RUN(commit_begin_wrong_segment_or_job_rejected);
    RUN(commit_result_rejected);
    RUN(commit_tick_watchdog_hold_safe);
    RUN(commit_begin_over_budget_hold_safe);
    RUN(commit_last_segment_to_done);
    RUN(recover_begin_target_to_run);
    RUN(recover_begin_other_segment_rejected);
    RUN(recover_full_rerun_then_commit);
    RUN(recover_tick_watchdog_hold_safe);
    RUN(recover_heartbeat_keeps_alive);
    RUN(hold_safe_rejects_begin_and_result);
    RUN(hold_safe_heartbeat_no_effect);
    RUN(hold_safe_tick_no_change);
    RUN(hold_safe_release_to_idle);
    RUN(hold_safe_release_then_new_job);
    RUN(done_rejects_begin_result_tick_quiet);
    RUN(done_release_to_idle);
    RUN(run_interlock_check_hold_safe);
    RUN(interlock_rejected_outside_run_or_wrong_args);
    RUN(format_shows_state);
    RUN(begin_without_deadline_rejected);
    RUN(heartbeats_do_not_extend_deadline);
    RUN(tick_deadline_hold_safe_while_alive);
    RUN(result_after_deadline_holds_safe);
    RUN(worked_after_deadline_commits);
    RUN(rule_no_evidence_holds);
    RUN(rule_no_evidence_before_stale);
    RUN(rule_stale_holds_even_a_failure_with_retries);
    RUN(rule_worked_commits);
    RUN(rule_unsure_holds_for_a_person);
    RUN(rule_failure_with_retries_left_recovers);
    RUN(rule_explicit_failed_is_never_retried);
    RUN(rule_unknown_verdict_refused);
    RUN(deadline_restarts_with_each_segment);
    RUN(alive_but_no_next_begin_after_commit_holds_safe);
    RUN(alive_but_no_rollback_begin_after_recover_holds_safe);
    RUN(contract_missing_or_bad_field_rejected);
    RUN(contract_fixed_at_first_begin_of_a_segment);
    RUN(contract_retry_budget_counts_attempts);
    RUN(contract_one_attempt_and_recovery_none_escalate);
    RUN(contract_recovery_retry_stays_on_segment);
    RUN(contract_precondition_refuses_new_job);
    RUN(contract_precondition_escalates_mid_job);
    RUN(contract_observation_is_one_shot);
    RUN(contract_post_checker_reported_in_run_only);
    RUN(late_begin_after_commit_holds_safe);
    RUN(checkpoint_fresh_and_consistent_allows_recover);
    RUN(checkpoint_missing_or_bad_field_holds_safe);
    RUN(stale_sensor_refuses_new_job);
    RUN(stale_sensor_mid_job_holds_safe);
    RUN(sensor_from_the_future_is_stale);
    RUN(no_reading_is_not_stale);
    RUN(stale_evidence_worked_holds_safe);
    RUN(fresh_evidence_at_limit_commits);
    RUN(evidence_from_the_future_is_stale);
    RUN(worked_without_reading_commits_as_before);
    RUN(stale_evidence_repeat_is_answered_not_reapplied);
    RUN(release_permitted_operator_only);
    RUN(action_id_repeat_begin_not_applied);
    RUN(action_id_repeat_result_does_not_commit_twice);
    RUN(action_id_reused_for_other_command_refused);
    RUN(action_id_zero_and_refused_commands_not_logged);
    RUN(action_ids_survive_next_job_and_ring_wraps);
    RUN(checkpoint_problem_codes);
    RUN(restart_hold_from_idle_needs_operator);
    RUN(lease_hold_mid_job);
    printf("test_core: %d passed, %d failed\n", n_pass, n_fail);
    return n_fail;
}
