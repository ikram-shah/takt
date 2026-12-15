/* takt_core.h — supervisor state machine, no OS calls (time is passed in). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#ifndef TAKT_CORE_H
#define TAKT_CORE_H

#include <stdint.h>
#include "takt_proto.h"

#define TAKT_HIST 32

typedef struct {
    uint8_t from, to, reason;
    uint8_t segment;
} takt_transition_t;

/* the cell as takt-mgr reads it from plc-sim (sensor snapshot), passed in with takt_observe() */
typedef struct {
    uint32_t valid;            /* 0: plc-sim could not be read */
    uint32_t goal_mask;        /* which segment goals physically hold */
    uint32_t pose_id;          /* robot pose (opaque id; 0 = unknown) */
    uint32_t velocity_mm_s;    /* tool speed */
    uint32_t gripper;          /* 0 open, 1 closed */
    uint32_t payload_id;       /* part in the gripper (0 = none) */
    uint32_t object_id;        /* the part being worked (0 = not seen) */
    uint32_t object_pose_id;   /* where that part is (0 = unknown) */
    uint32_t path_clear;       /* the way back to a checkpoint is clear */
    uint64_t sensor_ts_ms;     /* when the sensors last updated (same monotonic clock as now_ms) */
} takt_cell_t;

/* verified checkpoint: the cell at the start of a segment (the "last good pose" a RECOVER returns to) */
typedef struct {
    uint32_t taken;            /* 0: never captured */
    takt_cell_t cell;          /* the snapshot */
    uint64_t taken_ms;         /* when takt-mgr captured it */
    uint32_t pose_id;          /* the AI's own pose handle from BEGIN (kept for the RECOVER reply) */
} takt_checkpoint_t;
#define TAKT_SENSOR_MAX_AGE_MS 250u   /* a sensor value older than this is stale */
#define TAKT_REST_MM_S         2u     /* "velocity ~ 0": at most this */

/* action-ID log: the last TAKT_ACTIONS applied commands that carried an id (kept across jobs) */
#define TAKT_ACTIONS 16
typedef struct {
    uint32_t id, kind;              /* kind: 1 BEGIN, 2 RESULT */
    uint8_t  cmd[sizeof(takt_begin_t)];   /* the command as applied (for "same payload?") */
    takt_reply_t reply;             /* what it replied */
} takt_action_t;
typedef struct {
    takt_action_t a[TAKT_ACTIONS];
    uint32_t n;                     /* commands logged so far (ring index n % TAKT_ACTIONS) */
    uint32_t n_dup;                 /* repeats answered from the log (EALREADY) */
    uint32_t n_reuse;               /* ids reused with a different payload (EEXIST) */
} takt_actlog_t;

/* a segment's action contract, as accepted at its first BEGIN */
typedef struct {
    uint32_t deadline_ms, attempts, recovery, post_checker, escalation, pre_mask;
} takt_contract_t;

typedef struct {
    takt_state_t  state;
    takt_reason_t reason;
    uint32_t job_id;
    uint32_t n_segments;
    uint32_t segment;           /* current / last segment */
    uint32_t next_segment;      /* expected BEGIN after COMMIT / RECOVER */
    int32_t  last_good;         /* highest committed segment, -1 = none */
    uint32_t budget_ms;
    uint32_t hb_timeout_ms;
    uint64_t job_start_ms;
    uint64_t last_hb_ms;
    uint64_t seg_start_ms;      /* last progress event: BEGIN of the running segment, or the COMMIT / RECOVER decision */
    uint32_t seg_deadline_ms;   /* its deadline; heartbeats never move seg_start_ms */
    takt_checkpoint_t cp[TAKT_MAX_SEG]; /* verified checkpoint at the start of each segment */
    uint8_t  retries[TAKT_MAX_SEG];     /* retries used, by failed segment */
    takt_contract_t contract[TAKT_MAX_SEG];
    uint8_t  contract_set[TAKT_MAX_SEG];
    /* the cell as last observed by takt-mgr from plc-sim (takt_observe), consumed by the next BEGIN or verdict */
    takt_cell_t cell;
    uint32_t cell_seen;
    /* counters */
    uint32_t n_transitions;
    uint32_t n_commits, n_recovers, n_hold_safe, n_watchdog, n_jobs;
    takt_transition_t hist[TAKT_HIST];
    takt_actlog_t actions;
} takt_core_t;

void takt_init(takt_core_t *c);

/* a RESULT (or a CHECK's derived RESULT) that repeats a logged action id: EALREADY (*out = its first reply) or EEXIST
 * (id used for another command); 0 = not a repeat. takt_result does this itself; takt-mgr calls it first so a repeat
 * triggers no sensor read or interlock. Counts the repeat. */
int  takt_result_repeat(takt_core_t *c, const takt_result_t *r, takt_reply_t *out);
/* takt-mgr adds the checker's verdict and score to the logged reply of the CHECK it just applied (same id) */
void takt_action_note_reply(takt_core_t *c, uint32_t action_id, const takt_reply_t *reply);

/* Each returns 0 (EOK) or an errno (EINVAL, EPROTO, EBUSY, EPERM, EAGAIN) and leaves the state unchanged on error.
 * On success *out describes the state after the call and any PLC actions to apply.
 * takt_begin / takt_result with a non-zero action_id: EALREADY = a repeat of an applied command, *out is its first
 * reply and nothing was applied (the caller must not repeat its side effects); EEXIST = the id was used for a
 * different command, refused.
 * Stale sensor: a BEGIN whose cell reading (takt_observe) is valid but older than TAKT_SENSOR_MAX_AGE_MS never
 * starts motion: a new job is refused (EAGAIN), a running job goes to HOLD_SAFE (TAKT_R_STALE_SENSOR). The same holds
 * for a WORKED verdict: if the reading takt-mgr took for it is valid but stale, the segment is not committed (HOLD_SAFE,
 * TAKT_R_STALE_SENSOR). */
int  takt_begin(takt_core_t *c, const takt_begin_t *b, uint64_t now_ms, takt_reply_t *out);
int  takt_result(takt_core_t *c, const takt_result_t *r, uint64_t now_ms, takt_reply_t *out);
int  takt_heartbeat(takt_core_t *c, uint32_t job_id, uint64_t now_ms, takt_reply_t *out);
int  takt_release(takt_core_t *c, uint32_t job_id, uint64_t now_ms, takt_reply_t *out);
/* the cell's sensors, read by takt-mgr just before a BEGIN (precondition, checkpoint capture) or a verdict (checkpoint
 * check before RECOVER). One observation serves one command; none (or valid = 0) means "unknown". */
void takt_observe(takt_core_t *c, const takt_cell_t *cell);
/* why the checkpoint for a rollback to `target` cannot be trusted now (0 = it can); for tests and the log */
int  takt_checkpoint_problem(const takt_core_t *c, uint32_t target, uint64_t now);
/* outside events that end any motion: takt-mgr restarted after the previous one left mid-job (TAKT_R_RESTART), or
 * plc-sim's lease lapsed while takt-mgr was frozen (TAKT_R_LEASE). From any state, IDLE included, to HOLD_SAFE: only
 * an operator RELEASE (job_id as shown, 0 for a restart) leaves it. Returns the TAKT_ACT_* to apply. */
uint32_t takt_force_hold(takt_core_t *c, takt_reason_t why);
/* who may RELEASE a held cell or abort a job: the operator's uid only (unless takt-mgr runs with -A). takt-mgr calls it
 * with the client's euid from the kernel; on QNX the security policy is checked after it (takt:release). EOK or EPERM. */
int  takt_release_permitted(uint32_t client_euid, uint32_t operator_uid, int allow_any);
/* who judges the running segment's postcondition (TAKT_POST_*), 0 if no segment is running */
uint32_t takt_post_checker(const takt_core_t *c);
/* watchdog / budget check; returns TAKT_ACT_* to apply (0 if nothing changed) */
uint32_t takt_tick(takt_core_t *c, uint64_t now_ms);

/* interlock: a WORKED verdict for `seg` contradicted by the cell's own goal sensor. Only valid in RUN for the
 * current job and segment: RUN -> CHECK -> HOLD_SAFE (reason interlock), line stop. */
int  takt_interlock_hold(takt_core_t *c, uint32_t job_id, uint32_t seg, uint64_t now_ms, takt_reply_t *out);

/* adaptive rollback target: earliest segment < seg whose goal no longer holds, else seg itself */
uint32_t takt_rollback_target(uint32_t seg, uint32_t holds_mask);

/* human-readable status (what `cat /dev/takt` shows); returns length written (excl. NUL) */
int  takt_format(const takt_core_t *c, uint64_t now_ms, char *buf, int len);

#endif
