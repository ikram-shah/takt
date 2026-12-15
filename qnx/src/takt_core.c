/* takt_core.c — supervisor state machine. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 *
 *   IDLE --BEGIN(seg 0)--> RUN --RESULT--> CHECK --> COMMIT | RECOVER | HOLD_SAFE
 *   COMMIT  --BEGIN(seg+1)-->  RUN          (last segment committed -> DONE)
 *   RECOVER --BEGIN(target)--> RUN          (target = adaptive rollback segment)
 *   any active state --watchdog / budget--> HOLD_SAFE
 *   RUN | COMMIT | RECOVER --progress deadline passed (heartbeats do not extend it)--> HOLD_SAFE
 *   COMMIT | RECOVER --BEGIN whose contract precondition does not hold--> HOLD_SAFE (escalation)
 *   RUN --RECOVERABLE, but the target's checkpoint is not fresh and consistent--> HOLD_SAFE (checkpoint)
 *   any state --takt-mgr restarted mid-job / plc-sim lease lapsed--> HOLD_SAFE (restart / lease), operator release only
 * Every BEGIN carries an action contract (takt_proto.h); a BEGIN without a complete contract is refused.
 *   HOLD_SAFE | DONE | active --RELEASE--> IDLE
 */
#include <errno.h>
#include <string.h>
#include "takt_core.h"

#ifndef EOK
#define EOK 0
#endif

static int active(const takt_core_t *c) {
    return c->state == TAKT_RUN || c->state == TAKT_CHECK || c->state == TAKT_COMMIT ||
           c->state == TAKT_RECOVER;
}

static void go(takt_core_t *c, takt_state_t to, takt_reason_t why) {
    takt_transition_t *t = &c->hist[c->n_transitions % TAKT_HIST];
    t->from = (uint8_t)c->state;
    t->to = (uint8_t)to;
    t->reason = (uint8_t)why;
    t->segment = (uint8_t)c->segment;
    c->n_transitions++;
    c->state = to;
    c->reason = why;
    switch (to) {
    case TAKT_COMMIT: c->n_commits++; break;
    case TAKT_RECOVER: c->n_recovers++; break;
    case TAKT_HOLD_SAFE:
        c->n_hold_safe++;
        if (why == TAKT_R_WATCHDOG) c->n_watchdog++;
        break;
    default: break;
    }
}

static void fill(const takt_core_t *c, takt_reply_t *out, uint32_t actions) {
    if (!out) return;
    memset(out, 0, sizeof(*out));
    out->state = c->state;
    out->reason = c->reason;
    out->next_segment = c->next_segment;
    out->pose_id = (c->state == TAKT_RECOVER && c->cp[c->next_segment].taken) ? c->cp[c->next_segment].pose_id : 0;
    out->actions = actions;
    out->score_milli = -1;
}

void takt_init(takt_core_t *c) {
    memset(c, 0, sizeof(*c));
    c->state = TAKT_IDLE;
    c->last_good = -1;
}

uint32_t takt_rollback_target(uint32_t seg, uint32_t holds_mask) {
    for (uint32_t i = 0; i < seg && i < TAKT_MAX_SEG; i++)
        if (!(holds_mask & (1u << i))) return i;
    return seg;
}

/* budget check shared by every event; returns 1 if it forced HOLD_SAFE */
static int over_budget(takt_core_t *c, uint64_t now) {
    if (active(c) && now - c->job_start_ms > c->budget_ms) {
        go(c, TAKT_HOLD_SAFE, TAKT_R_BUDGET);
        return 1;
    }
    return 0;
}

/* progress deadline: a segment in RUN must report its verdict within seg_deadline_ms of its BEGIN, and after a
 * COMMIT or RECOVER the next BEGIN must come within the same time of that decision. Only those progress events set
 * seg_start_ms; heartbeats and other traffic never move it. Returns 1 if it forced HOLD_SAFE. */
static int over_deadline(takt_core_t *c, uint64_t now) {
    int waiting = c->state == TAKT_RUN || c->state == TAKT_COMMIT || c->state == TAKT_RECOVER;
    if (waiting && now - c->seg_start_ms > c->seg_deadline_ms) {
        go(c, TAKT_HOLD_SAFE, TAKT_R_DEADLINE);
        return 1;
    }
    return 0;
}

void takt_observe(takt_core_t *c, const takt_cell_t *cell) {
    c->cell = *cell;
    c->cell_seen = 1;
}
static int fresh(const takt_cell_t *k, uint64_t at) {
    return k->sensor_ts_ms <= at && at - k->sensor_ts_ms <= TAKT_SENSOR_MAX_AGE_MS;
}

/* 0 if a rollback to `target` may use its checkpoint now, given the current observation c->cell; else a code:
 *  1 none taken  2 incomplete  3 stale when taken  4 moving when taken  5 no current reading  6 current reading stale
 *  7 recovery path blocked  8 gripper / payload / part no longer match */
int takt_checkpoint_problem(const takt_core_t *c, uint32_t target, uint64_t now) {
    if (target >= TAKT_MAX_SEG || !c->cp[target].taken) return 1;
    const takt_checkpoint_t *k = &c->cp[target];
    const takt_cell_t *a = &k->cell, *b = &c->cell;
    if (!a->valid || a->pose_id == 0 || a->object_id == 0 || a->object_pose_id == 0) return 2;
    if (!fresh(a, k->taken_ms)) return 3;
    if (a->velocity_mm_s > TAKT_REST_MM_S) return 4;
    if (!c->cell_seen || !b->valid) return 5;
    if (!fresh(b, now)) return 6;
    if (!b->path_clear) return 7;
    if (b->gripper != a->gripper || b->payload_id != a->payload_id || b->object_id != a->object_id) return 8;
    return 0;
}

uint32_t takt_post_checker(const takt_core_t *c) {
    return c->state == TAKT_RUN && c->segment < TAKT_MAX_SEG ? c->contract[c->segment].post_checker : 0;
}

/* a complete, well-formed contract: every field present and in range */
static int contract_ok(const takt_begin_t *b) {
    return b->contract == TAKT_CONTRACT_V1 && b->deadline_ms > 0 && b->attempts >= 1 && b->attempts <= TAKT_MAX_ATTEMPTS &&
           b->recovery >= TAKT_RECOVERY_ADAPTIVE && b->recovery <= TAKT_RECOVERY_NONE &&
           b->post_checker >= TAKT_POST_BUILTIN && b->post_checker <= TAKT_POST_CLIENT && b->escalation == TAKT_ESC_HOLD_SAFE;
}
static takt_contract_t contract_of(const takt_begin_t *b) {
    takt_contract_t k = {b->deadline_ms, b->attempts, b->recovery, b->post_checker, b->escalation, b->pre_mask};
    return k;
}

static int begin_apply(takt_core_t *c, const takt_begin_t *b, uint64_t now, takt_reply_t *out) {
    uint32_t actions = 0;
    if (!contract_ok(b) || b->segment >= TAKT_MAX_SEG) return EINVAL;   /* no budget, no deadline, ...: refused */
    takt_contract_t k = contract_of(b);
    /* the precondition, judged on the observation takt-mgr made just before this BEGIN (one-shot) */
    int seen = c->cell_seen && c->cell.valid;
    takt_cell_t cell = c->cell;
    c->cell_seen = 0;
    int stale = seen && !fresh(&cell, now);   /* a reading, but too old to act on */
    int pre_met = b->pre_mask == 0 || (seen && !stale && (cell.goal_mask & b->pre_mask) == b->pre_mask);
    if (c->state == TAKT_IDLE) {
        if (b->segment != 0 || b->n_segments == 0 || b->n_segments > TAKT_MAX_SEG || b->budget_ms == 0 ||
            b->hb_timeout_ms == 0)
            return EINVAL;
        if (stale || !pre_met) return EAGAIN;   /* nothing has moved yet: refuse to start the job */
        takt_actlog_t log = c->actions;
        uint32_t n_jobs = c->n_jobs, nt = c->n_transitions, ncm = c->n_commits, nrc = c->n_recovers,
                 nhs = c->n_hold_safe, nwd = c->n_watchdog;
        takt_transition_t hist[TAKT_HIST];
        memcpy(hist, c->hist, sizeof(hist));
        takt_init(c);   /* fresh job, keep lifetime counters + history */
        c->n_jobs = n_jobs + 1; c->n_transitions = nt; c->n_commits = ncm; c->n_recovers = nrc;
        c->n_hold_safe = nhs; c->n_watchdog = nwd;
        memcpy(c->hist, hist, sizeof(hist));
        c->actions = log;
        c->job_id = b->job_id;
        c->n_segments = b->n_segments;
        c->budget_ms = b->budget_ms;
        c->hb_timeout_ms = b->hb_timeout_ms;
        c->job_start_ms = now;
        actions |= TAKT_ACT_CLAMP;
    } else if (c->state == TAKT_COMMIT || c->state == TAKT_RECOVER) {
        if (b->job_id != c->job_id) return EPERM;
        if (b->segment != c->next_segment) return EPROTO;
        if (c->contract_set[b->segment] && memcmp(&c->contract[b->segment], &k, sizeof k) != 0)
            return EINVAL;   /* a segment's contract is fixed at its first BEGIN (no raising the retry budget later) */
        if (over_budget(c, now) || over_deadline(c, now)) { fill(c, out, TAKT_ACT_LINE_STOP); return EOK; }
        if (stale) {   /* the cell's state is unknown now: do not start the next motion */
            c->segment = b->segment;
            go(c, TAKT_HOLD_SAFE, TAKT_R_STALE_SENSOR);
            fill(c, out, TAKT_ACT_LINE_STOP);
            return EOK;
        }
        if (!pre_met) {   /* escalation (TAKT_ESC_HOLD_SAFE): the segment does not start */
            c->segment = b->segment;
            go(c, TAKT_HOLD_SAFE, TAKT_R_PRECONDITION);
            fill(c, out, TAKT_ACT_LINE_STOP);
            return EOK;
        }
    } else if (c->state == TAKT_HOLD_SAFE || c->state == TAKT_RUN || c->state == TAKT_CHECK ||
               c->state == TAKT_DONE) {
        return EBUSY;
    } else {
        return EPROTO;
    }
    c->segment = b->segment;
    if (!c->contract_set[b->segment]) { c->contract[b->segment] = k; c->contract_set[b->segment] = 1; }
    /* the checkpoint for a segment is taken the first time it starts (end of the previous segment), from the cell's
     * own sensors as takt-mgr read them for this BEGIN; with no reading it is recorded as not valid */
    if (!c->cp[b->segment].taken) {
        takt_checkpoint_t *cp = &c->cp[b->segment];
        cp->taken = 1;
        cp->cell = cell;
        cp->cell.valid = (uint32_t)seen;
        cp->taken_ms = now;
        cp->pose_id = b->pose_id;
    }
    c->last_hb_ms = now;
    c->seg_start_ms = now;
    c->seg_deadline_ms = b->deadline_ms;
    go(c, TAKT_RUN, TAKT_R_BEGIN);
    fill(c, out, actions);
    return EOK;
}

/* The decision for a reported step, in the published order (12 Dec 2026, experiments/judge_vectors.md):
 *   [job budget spent -> HOLD (budget): the cell's hard cycle limit, which takt-mgr's kernel timer enforces on QNX
 *    before any late result can arrive]
 *   no evidence -> HOLD (no_evidence); stale evidence -> HOLD (stale_sensor);
 *   worked (score >= commit line) -> COMMIT; unsure (between the lines) -> HOLD (unsure);
 *   failed (at or below the fail line): past the step's time -> HOLD (deadline); no retries left -> HOLD
 *   (budget_spent); else RECOVER (retry_in_budget), back to the last good step if its checkpoint is trustworthy.
 *   An explicit FAILED from a checker (RESULT) is never retried: HOLD (unrecoverable). */
static int result_apply(takt_core_t *c, const takt_result_t *r, uint64_t now, takt_reply_t *out) {
    if (c->state != TAKT_RUN) { c->cell_seen = 0; return EPROTO; }
    if (r->job_id != c->job_id) return EPERM;
    if (r->segment != c->segment || r->verdict > TAKT_V_MAX) return EINVAL;
    c->last_hb_ms = now;   /* a result is proof of life */
    if (over_budget(c, now)) { c->cell_seen = 0; fill(c, out, TAKT_ACT_LINE_STOP); return EOK; }

    go(c, TAKT_CHECK, TAKT_R_RESULT);
    uint32_t actions = 0;
    const takt_reason_t hold_why =
        r->verdict == TAKT_V_NO_EVIDENCE ? TAKT_R_NO_EVIDENCE :
        (c->cell_seen && c->cell.valid && !fresh(&c->cell, now)) ? TAKT_R_STALE_SENSOR :   /* old evidence is not evidence */
        r->verdict == TAKT_V_UNSURE ? TAKT_R_UNSURE :
        r->verdict == TAKT_V_FAILED ? TAKT_R_UNRECOVERABLE : TAKT_R_NONE;
    if (hold_why != TAKT_R_NONE) {
        go(c, TAKT_HOLD_SAFE, hold_why);
        actions |= TAKT_ACT_LINE_STOP;
    } else if (r->verdict == TAKT_V_WORKED) {
        c->last_good = (int32_t)r->segment;
        if (r->segment + 1 >= c->n_segments) {
            go(c, TAKT_COMMIT, TAKT_R_WORKED);
            go(c, TAKT_DONE, TAKT_R_WORKED);
            c->next_segment = 0;
            actions |= TAKT_ACT_UNCLAMP;
        } else {
            go(c, TAKT_COMMIT, TAKT_R_WORKED);
            c->next_segment = r->segment + 1;
            c->seg_start_ms = now;   /* the next BEGIN is due within the deadline */
        }
    } else {   /* TAKT_V_RECOVERABLE: the step failed */
        const takt_contract_t *k = &c->contract[r->segment];
        if (now - c->seg_start_ms > c->seg_deadline_ms) {   /* past the step's time in the beat: no time to retry */
            go(c, TAKT_HOLD_SAFE, TAKT_R_DEADLINE);
            actions |= TAKT_ACT_LINE_STOP;
        } else if (k->recovery == TAKT_RECOVERY_NONE || (uint32_t)c->retries[r->segment] + 1u >= k->attempts) {
            /* the contract's retry budget counts attempts, the first included; recovery NONE allows no retry */
            go(c, TAKT_HOLD_SAFE, TAKT_R_BUDGET_SPENT);
            actions |= TAKT_ACT_LINE_STOP;
        } else {
            uint32_t target = k->recovery == TAKT_RECOVERY_RETRY ? r->segment : takt_rollback_target(r->segment, r->holds_mask);
            if (takt_checkpoint_problem(c, target, now)) {   /* the way back cannot be trusted: do not move */
                go(c, TAKT_HOLD_SAFE, TAKT_R_CHECKPOINT);
                actions |= TAKT_ACT_LINE_STOP;
            } else {
                c->retries[r->segment]++;
                c->next_segment = target;
                if ((int32_t)c->next_segment <= c->last_good) c->last_good = (int32_t)c->next_segment - 1;
                go(c, TAKT_RECOVER, TAKT_R_RETRY_IN_BUDGET);
                c->seg_start_ms = now;   /* the rollback BEGIN is due within the deadline */
            }
        }
    }
    c->cell_seen = 0;   /* one observation, one decision */
    fill(c, out, actions);
    return EOK;
}

int takt_interlock_hold(takt_core_t *c, uint32_t job_id, uint32_t seg, uint64_t now, takt_reply_t *out) {
    if (c->state != TAKT_RUN) return EPROTO;
    if (job_id != c->job_id) return EPERM;
    if (seg != c->segment) return EINVAL;
    c->last_hb_ms = now;
    go(c, TAKT_CHECK, TAKT_R_RESULT);
    go(c, TAKT_HOLD_SAFE, TAKT_R_INTERLOCK);
    fill(c, out, TAKT_ACT_LINE_STOP);
    return EOK;
}

int takt_heartbeat(takt_core_t *c, uint32_t job_id, uint64_t now, takt_reply_t *out) {
    if (c->state == TAKT_IDLE) return EPROTO;
    if (job_id != c->job_id) return EPERM;
    uint32_t actions = 0;
    if (active(c)) {
        if (over_budget(c, now) || over_deadline(c, now)) actions |= TAKT_ACT_LINE_STOP;
        else c->last_hb_ms = now;   /* liveness only: the segment deadline is unchanged */
    }
    fill(c, out, actions);   /* HOLD_SAFE / DONE: heartbeat accepted, no effect */
    return EOK;
}

int takt_release(takt_core_t *c, uint32_t job_id, uint64_t now, takt_reply_t *out) {
    (void)now;
    if (c->state == TAKT_IDLE) return EPROTO;
    if (job_id != c->job_id) return EPERM;
    uint32_t actions = 0;
    if (c->state == TAKT_HOLD_SAFE) actions |= TAKT_ACT_LINE_START;
    if (active(c)) actions |= TAKT_ACT_UNCLAMP;   /* operator abort of a running job */
    go(c, TAKT_IDLE, TAKT_R_RELEASE);
    c->next_segment = 0;
    fill(c, out, actions);
    return EOK;
}

int takt_release_permitted(uint32_t client_euid, uint32_t operator_uid, int allow_any) {
    return allow_any || client_euid == operator_uid ? EOK : EPERM;
}

uint32_t takt_force_hold(takt_core_t *c, takt_reason_t why) {
    if (c->state == TAKT_HOLD_SAFE) return 0;
    go(c, TAKT_HOLD_SAFE, why);
    c->next_segment = 0;
    return TAKT_ACT_LINE_STOP;
}

uint32_t takt_tick(takt_core_t *c, uint64_t now) {
    if (!active(c)) return 0;
    if (over_budget(c, now)) return TAKT_ACT_LINE_STOP;
    if (over_deadline(c, now)) return TAKT_ACT_LINE_STOP;
    if (now - c->last_hb_ms > c->hb_timeout_ms) {
        go(c, TAKT_HOLD_SAFE, TAKT_R_WATCHDOG);
        return TAKT_ACT_LINE_STOP;
    }
    return 0;
}

/* ---- action IDs: a command repeated (a retransmit) is answered, never applied twice ---- */
#define KIND_BEGIN  1u
#define KIND_RESULT 2u
/* -1: not in the log (apply it); EALREADY: same command, *out = its reply; EEXIST: id used for something else */
static int action_lookup(takt_core_t *c, uint32_t kind, uint32_t id, const void *cmd, size_t len, takt_reply_t *out) {
    takt_actlog_t *l = &c->actions;
    uint32_t n = l->n < TAKT_ACTIONS ? l->n : TAKT_ACTIONS;
    for (uint32_t i = 0; i < n; i++) {
        const takt_action_t *a = &l->a[i];
        if (a->id != id) continue;
        if (a->kind == kind && memcmp(a->cmd, cmd, len) == 0) {
            if (out) *out = a->reply;
            l->n_dup++;
            return EALREADY;
        }
        l->n_reuse++;
        return EEXIST;
    }
    return -1;
}
static void action_record(takt_core_t *c, uint32_t kind, uint32_t id, const void *cmd, size_t len, const takt_reply_t *out) {
    takt_action_t *a = &c->actions.a[c->actions.n % TAKT_ACTIONS];
    memset(a, 0, sizeof *a);
    a->id = id;
    a->kind = kind;
    memcpy(a->cmd, cmd, len);
    if (out) a->reply = *out;
    c->actions.n++;
}

int takt_begin(takt_core_t *c, const takt_begin_t *b, uint64_t now, takt_reply_t *out) {
    if (b->action_id) {
        int d = action_lookup(c, KIND_BEGIN, b->action_id, b, sizeof *b, out);
        if (d >= 0) { c->cell_seen = 0; return d; }
    }
    takt_reply_t tmp;
    if (!out) out = &tmp;
    int rc = begin_apply(c, b, now, out);
    if (rc == EOK && b->action_id) action_record(c, KIND_BEGIN, b->action_id, b, sizeof *b, out);
    return rc;
}

int takt_result_repeat(takt_core_t *c, const takt_result_t *r, takt_reply_t *out) {
    if (!r->action_id) return 0;
    int d = action_lookup(c, KIND_RESULT, r->action_id, r, sizeof *r, out);
    if (d < 0) return 0;
    c->cell_seen = 0;
    return d;
}

void takt_action_note_reply(takt_core_t *c, uint32_t action_id, const takt_reply_t *reply) {
    if (!action_id || !c->actions.n) return;
    takt_action_t *a = &c->actions.a[(c->actions.n - 1) % TAKT_ACTIONS];
    if (a->id == action_id && a->kind == KIND_RESULT) a->reply = *reply;
}

int takt_result(takt_core_t *c, const takt_result_t *r, uint64_t now, takt_reply_t *out) {
    int d = takt_result_repeat(c, r, out);
    if (d) return d;
    takt_reply_t tmp;
    if (!out) out = &tmp;
    int rc = result_apply(c, r, now, out);
    if (rc == EOK && r->action_id) action_record(c, KIND_RESULT, r->action_id, r, sizeof *r, out);
    return rc;
}
