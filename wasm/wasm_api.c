/* wasm_api.c — judge-app/abi/takt_wasm.h (ABI 1) on top of Takt's real decision code.
 *
 * Argument translation only. Every decision is made by the same functions takt-mgr calls on each devctl:
 *   begin   -> takt_observe() + takt_begin()                                   (takt-mgr: TAKT_DCMD_BEGIN)
 *   result  -> takt_checker_run() + takt_verdict_from_score() + takt_observe() + takt_result()
 *                                                                              (takt-mgr: TAKT_DCMD_CHECK + decide())
 *   hb      -> takt_heartbeat()                                                (takt-mgr: TAKT_DCMD_HEARTBEAT)
 *   tick    -> takt_tick()                                     (takt-mgr: the kernel timer pulse, watchdog_tick())
 *   release -> takt_release_permitted() + takt_release()                       (takt-mgr: TAKT_DCMD_RELEASE)
 * Sources: qnx/src/takt_core.c, qnx/src/takt_checker.c, qnx/checkers/score_checker.c (all built unchanged).
 *
 * The translation, stated once:
 *  - time: now_ms comes in; the core sees BASE + now_ms (BASE lets an evidence age reach back before t = 0).
 *    No clock is read anywhere in this build.
 *  - a scenario step is a one-segment job: BEGIN(step 1) = segment 0 of a 1-segment job. Its action contract is
 *    built from the reset() config: budget = deadline = takt_ms, hb_timeout = hb_timeout_ms,
 *    attempts = retry_budget + 1 (the contract counts the first attempt), adaptive recovery, takt-mgr's plugin
 *    checker, escalate to HOLD_SAFE, no precondition, action_id as given.
 *  - the cell's sensors: on QNX takt-mgr reads plc-sim just before each BEGIN and verdict. Here the reading is the
 *    cell plc-sim starts with (at rest at pose 1, gripper closed on part 1, path clear), stamped now for a BEGIN and
 *    now - evidence_age_ms for a RESULT. evidence_max_age_ms must equal the core's TAKT_SENSOR_MAX_AGE_MS.
 *  - the score: replayed through the score checker (one frame, feature 0 = score) and judged by
 *    takt_verdict_from_score() with the reset() thresholds, exactly as takt-mgr's CHECK does with a plugin.
 *    NO_EVIDENCE is a NaN frame: the checker run gives NaN, which is the NO_EVIDENCE verdict (HOLD). The outcome OK / FAIL is not used:
 *    on QNX the verdict comes from the checker's score, never from the AI's own claim.
 *  - action ids: a scenario's action id names one attempt (its BEGIN and its RESULT share it); in Takt's protocol an
 *    action id names one command, and an id reused for a different command is refused (EEXIST). So attempt A sends
 *    BEGIN with id 2A and RESULT with id 2A+1 (A < 2^31); a repeated RESULT repeats 2A+1 and gets EALREADY.
 *  - role: on QNX RELEASE is checked against the client's euid (and then the security policy). Here AI = uid 1000,
 *    OPERATOR = uid 0 = takt-mgr's default operator; the browser has no kernel, so no policy check.
 *  - reply: EALREADY (a repeated action id) -> DUPLICATE; any other refusal (errno) -> REFUSED; otherwise the state
 *    after the call: HOLD_SAFE -> HOLD, COMMIT / DONE after a result -> COMMIT, RECOVER after a result -> RECOVER,
 *    IDLE after a release -> RELEASED, else ACK. reason = the core's takt_reason_t (takt_reason_name()).
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#include <errno.h>
#include <string.h>
#include "takt_core.h"
#include "takt_checker.h"
#include "takt_wasm.h"
#include "takt_chain.h"

#ifndef EOK
#define EOK 0
#endif

#define EXPORT __attribute__((visibility("default")))
#define BASE_MS (1ull << 30)   /* ~12 days: room for any evidence age before t = 0 */
#define JOB 1u
#define AI_UID 1000u
#define OPERATOR_UID 0u        /* takt-mgr -O default */

extern const takt_checker_t takt_score_checker;

static takt_core_t core;
static takt_thresholds_t thr = TAKT_DEFAULT_THRESHOLDS;
static uint32_t cfg_budget, cfg_hb, cfg_attempts, cfg_ok;
static uint32_t last_reason;

static uint64_t T(uint32_t now_ms) { return BASE_MS + now_ms; }

/* plc-sim's start-up cell (qnx/src/plc_sim.c `st`), read at time ts */
static void observe(uint64_t ts) {
    takt_cell_t k;
    memset(&k, 0, sizeof k);
    k.valid = 1; k.goal_mask = 0; k.pose_id = 1; k.velocity_mm_s = 0; k.gripper = 1; k.payload_id = 1;
    k.object_id = 1; k.object_pose_id = 1; k.path_clear = 1; k.sensor_ts_ms = ts;
    takt_observe(&core, &k);
}

static int32_t reply_of(int rc, const takt_reply_t *o, int call_result, int call_release) {
    if (rc == EALREADY) { last_reason = o->reason; return TW_DUPLICATE; }
    if (rc != EOK) { last_reason = core.reason; return TW_REFUSED; }
    last_reason = o->reason;
    switch (o->state) {
    case TAKT_HOLD_SAFE: return TW_HOLD;
    case TAKT_COMMIT: case TAKT_DONE: return call_result ? TW_COMMIT : TW_ACK;
    case TAKT_RECOVER: return call_result ? TW_RECOVER : TW_ACK;
    case TAKT_IDLE: return call_release ? TW_RELEASED : TW_ACK;
    default: return TW_ACK;
    }
}

EXPORT uint32_t takt_wasm_abi(void) { return TAKT_WASM_ABI; }

EXPORT int32_t takt_wasm_reset(uint32_t retry_budget, uint32_t takt_ms, uint32_t hb_timeout_ms,
                               uint32_t evidence_max_age_ms, float commit_threshold, float fail_threshold) {
    takt_init(&core);
    last_reason = TAKT_R_NONE;
    cfg_budget = takt_ms;
    cfg_hb = hb_timeout_ms;
    cfg_attempts = retry_budget + 1u;
    thr.worked = commit_threshold;
    thr.recoverable = fail_threshold;
    /* the same limits takt-mgr enforces: thresholds as its CONFIG accepts them; the freshness limit is the core's
     * compile-time constant, so a different value would be silently ignored: refuse it instead */
    cfg_ok = evidence_max_age_ms == TAKT_SENSOR_MAX_AGE_MS && cfg_attempts >= 1u && cfg_attempts <= TAKT_MAX_ATTEMPTS &&
             takt_ms > 0 && hb_timeout_ms > 0 && fail_threshold > 0.0f && fail_threshold < commit_threshold &&
             commit_threshold <= 1.0f;
    return cfg_ok ? 0 : -EINVAL;
}

EXPORT int32_t takt_wasm_begin(uint32_t now_ms, uint32_t action_id, uint32_t step) {
    takt_reply_t o;
    memset(&o, 0, sizeof o);
    if (!cfg_ok) return reply_of(EINVAL, &o, 0, 0);
    takt_begin_t b;
    memset(&b, 0, sizeof b);
    b.job_id = JOB; b.segment = step - 1u; b.n_segments = 1; b.budget_ms = cfg_budget; b.hb_timeout_ms = cfg_hb;
    b.pose_id = step; b.deadline_ms = cfg_budget; b.contract = TAKT_CONTRACT_V1; b.attempts = cfg_attempts;
    b.recovery = TAKT_RECOVERY_ADAPTIVE; b.post_checker = TAKT_POST_PLUGIN; b.escalation = TAKT_ESC_HOLD_SAFE;
    b.pre_mask = 0; b.action_id = 2u * action_id;
    observe(T(now_ms));
    int rc = takt_begin(&core, &b, T(now_ms), &o);
    return reply_of(rc, &o, 0, 0);
}

EXPORT int32_t takt_wasm_result(uint32_t now_ms, uint32_t action_id, int32_t outcome, float score,
                                uint32_t evidence_age_ms) {
    takt_reply_t o;
    memset(&o, 0, sizeof o);
    if (!cfg_ok) return reply_of(EINVAL, &o, 1, 0);
    float frame = outcome == TW_NO_EVIDENCE ? __builtin_nanf("") : score;
    takt_window_t w = {1, 1, &frame};
    float s = takt_checker_run(&takt_score_checker, NULL, core.segment, &w);
    takt_result_t r = {JOB, core.segment, takt_verdict_from_score(s, &thr), 0, 2u * action_id + 1u};
    int rc = takt_result_repeat(&core, &r, &o);   /* a retransmit: answered, nothing applied (takt-mgr does this first) */
    if (!rc) {
        observe(T(now_ms) - evidence_age_ms);
        rc = takt_result(&core, &r, T(now_ms), &o);
    }
    return reply_of(rc, &o, 1, 0);
}

EXPORT int32_t takt_wasm_hb(uint32_t now_ms) {
    takt_reply_t o;
    memset(&o, 0, sizeof o);
    if (!cfg_ok) return reply_of(EINVAL, &o, 0, 0);
    return reply_of(takt_heartbeat(&core, JOB, T(now_ms), &o), &o, 0, 0);
}

EXPORT int32_t takt_wasm_tick(uint32_t now_ms) {
    takt_reply_t o;
    memset(&o, 0, sizeof o);
    if (!cfg_ok) return reply_of(EINVAL, &o, 0, 0);
    (void)takt_tick(&core, T(now_ms));
    o.state = core.state;
    o.reason = core.reason;
    return reply_of(EOK, &o, 0, 0);
}

EXPORT int32_t takt_wasm_release(uint32_t now_ms, int32_t role) {
    takt_reply_t o;
    memset(&o, 0, sizeof o);
    if (!cfg_ok) return reply_of(EINVAL, &o, 0, 1);
    int rc = takt_release_permitted(role == TW_ROLE_OPERATOR ? OPERATOR_UID : AI_UID, OPERATOR_UID, 0);
    if (rc == EOK) rc = takt_release(&core, JOB, T(now_ms), &o);
    return reply_of(rc, &o, 0, 1);
}

EXPORT uint32_t takt_wasm_reason(void) { return last_reason; }
EXPORT const char *takt_wasm_reason_text(uint32_t reason) { return takt_reason_name(reason); }

EXPORT uint32_t takt_wasm_retries_left(void) {
    uint32_t s = core.segment < TAKT_MAX_SEG ? core.segment : 0;
    if (!core.contract_set[s]) return cfg_attempts ? cfg_attempts - 1u : 0;
    uint32_t used = core.retries[s] + 1u;
    return core.contract[s].attempts > used ? core.contract[s].attempts - used : 0;
}

EXPORT uint32_t takt_wasm_state(void) {
    switch (core.state) {
    case TAKT_IDLE: case TAKT_DONE: return 0;
    case TAKT_HOLD_SAFE: return 2;
    default: return 1;
    }
}

/* ---- the record chain: Takt's own link rule (qnx/src/takt_chain.c, the same function takt-mgr's verifier uses) ---- */
static uint8_t scratch[4096];   /* record bytes in, link out; a trace record is at most TAKT_TRACE_LINE_MAX (640) */

EXPORT uint8_t *takt_wasm_buf(uint32_t len) { return len <= sizeof scratch ? scratch : (uint8_t *)0; }

EXPORT void takt_wasm_chain_link(const uint8_t *prev32, const uint8_t *rec, uint32_t len, uint8_t *out32) {
    takt_chain_link(prev32, rec, len, out32);   /* argument translation only */
}
