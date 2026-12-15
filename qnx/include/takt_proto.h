/* takt_proto.h — wire protocol for /dev/takt and /dev/takt/plc (devctl). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#ifndef TAKT_PROTO_H
#define TAKT_PROTO_H

#include <stdint.h>
#ifdef __QNXNTO__
#include <devctl.h>
#else
/* host builds of the core tests only need the struct layout, not the dcmd encoding */
#define _DCMD_MISC 0
#define __DIOTF(c, n, t) ((c) + (n))
#define __DION(c, n) ((c) + (n))
#define __DIOF(c, n, t) ((c) + (n))
#endif

#define TAKT_PATH      "/dev/takt"
#define TAKT_PLC_PATH  "/dev/takt/plc"
#define TAKT_CTL_PATH  "/dev/takt/ctl"
#define TAKT_MAX_SEG   16

/* ----- supervisor states ----- */
typedef enum {
    TAKT_IDLE = 0,   /* no job */
    TAKT_RUN,        /* a segment is executing; heartbeats expected */
    TAKT_CHECK,      /* checker verdict being evaluated (transient, inside RESULT) */
    TAKT_COMMIT,     /* segment committed; waiting for BEGIN of the next segment */
    TAKT_RECOVER,    /* rollback ordered; waiting for BEGIN of the rollback target */
    TAKT_HOLD_SAFE,  /* stopped; only RELEASE leaves this state */
    TAKT_DONE,       /* last segment committed; RELEASE returns to IDLE */
    TAKT_NSTATES
} takt_state_t;

/* why the last transition happened */
typedef enum {
    TAKT_R_NONE = 0,
    TAKT_R_BEGIN,
    TAKT_R_RESULT,
    TAKT_R_WORKED,
    TAKT_R_RECOVERABLE,
    TAKT_R_UNRECOVERABLE,     /* checker said FAILED */
    TAKT_R_RETRIES_EXHAUSTED,
    TAKT_R_BUDGET,            /* per-job cycle budget exceeded */
    TAKT_R_WATCHDOG,          /* heartbeats stopped */
    TAKT_R_RELEASE,
    TAKT_R_INTERLOCK,         /* checker said WORKED but the cell's own goal sensor disagrees */
    TAKT_R_DEADLINE,          /* the segment did not report a verdict within its deadline (heartbeats do not extend it) */
    TAKT_R_PRECONDITION,      /* the contract's precondition (cell goals) did not hold when the segment was to start */
    TAKT_R_CHECKPOINT,        /* RECOVER refused: the checkpoint is incomplete, stale, not at rest, or no longer matches */
    TAKT_R_RESTART,           /* takt-mgr (re)started while plc-sim held a lease or a lapsed-lease stop: operator must ack */
    TAKT_R_LEASE,             /* plc-sim's lease lapsed (takt-mgr was frozen): plc-sim already stopped the line */
    TAKT_R_STALE_SENSOR,      /* the cell's sensor reading for a BEGIN was older than TAKT_SENSOR_MAX_AGE_MS: no motion */
    /* the published decision rule (12 Dec): no evidence -> HOLD; stale -> HOLD; worked -> COMMIT; unsure -> HOLD;
     * failed: past the step's time -> HOLD (deadline), no retries left -> HOLD, else RECOVER */
    TAKT_R_NO_EVIDENCE,       /* the checker had no evidence for the step */
    TAKT_R_UNSURE,            /* the checker's score was between the fail and commit lines: a person decides */
    TAKT_R_RETRY_IN_BUDGET,   /* the step failed with time and retries left: retry from the last good step */
    TAKT_R_BUDGET_SPENT,      /* the step failed and every allowed retry is used */
    TAKT_R_NREASONS
} takt_reason_t;

/* checker verdict for a segment. From a checker score (takt_verdict_from_score): >= commit line WORKED; above the fail
 * line UNSURE; at or below it RECOVERABLE (a failure: retried while time and retries last); no evidence NO_EVIDENCE.
 * FAILED is an explicit "do not retry" a checker may send by RESULT; a score never maps to it. */
typedef enum {
    TAKT_V_WORKED = 0,
    TAKT_V_RECOVERABLE = 1,
    TAKT_V_FAILED = 2,
    TAKT_V_UNSURE = 3,
    TAKT_V_NO_EVIDENCE = 4
} takt_verdict_t;
#define TAKT_V_MAX TAKT_V_NO_EVIDENCE

/* side effects the manager must apply to the PLC */
#define TAKT_ACT_CLAMP       0x1u  /* job starts: clamp the fixture */
#define TAKT_ACT_UNCLAMP     0x2u  /* job done: release the fixture */
#define TAKT_ACT_LINE_STOP   0x4u  /* entered HOLD_SAFE: stop the line */
#define TAKT_ACT_LINE_START  0x8u  /* released from HOLD_SAFE: restart the line */

/* ----- devctl payloads for /dev/takt ----- */
typedef struct {
    uint32_t job_id;
    uint32_t segment;         /* segment about to run */
    uint32_t n_segments;      /* used when segment 0 starts a job */
    uint32_t budget_ms;       /* per-job cycle budget (job start only) */
    uint32_t hb_timeout_ms;   /* watchdog timeout (job start only) */
    uint32_t pose_id;         /* checkpoint pose handle for the start of this segment */
    uint32_t deadline_ms;     /* this segment must report a verdict (RESULT / CHECK) within this time of its BEGIN;
                               * required (> 0). Heartbeats prove the AI is alive, they never extend the deadline. */
    /* ---- action contract for this segment (fixed at the segment's first BEGIN; a later BEGIN of the same segment
     *      must carry the same contract). Every field is required: 0 means "missing" and the BEGIN is refused. ---- */
    uint32_t contract;        /* TAKT_CONTRACT_V1 */
    uint32_t attempts;        /* retry budget: attempts allowed for this segment, including the first (1..TAKT_MAX_ATTEMPTS) */
    uint32_t recovery;        /* TAKT_RECOVERY_*: what a RECOVERABLE verdict may do */
    uint32_t post_checker;    /* TAKT_POST_*: who judges the postcondition */
    uint32_t escalation;      /* TAKT_ESC_*: what happens when the contract cannot be met */
    uint32_t pre_mask;        /* precondition: these cell goals (plc-sim's sensor) must hold before the segment starts;
                               * 0 = none. Not met: a new job is refused (EAGAIN); a running job escalates. */
    uint32_t action_id;       /* the client's id for this command (0 = none). A repeat of an applied id with the same
                               * payload gets the first reply back with EALREADY and changes nothing; the same id with a
                               * different payload is refused with EEXIST. Ids are remembered across jobs. */
} takt_begin_t;
#define TAKT_CONTRACT_V1        0x54414b31u   /* "TAK1" */
#define TAKT_MAX_ATTEMPTS       8u
#define TAKT_RECOVERY_ADAPTIVE  1u   /* roll back to the earliest segment whose goal no longer holds */
#define TAKT_RECOVERY_RETRY     2u   /* retry this segment only */
#define TAKT_RECOVERY_NONE      3u   /* no recovery: a RECOVERABLE verdict escalates */
#define TAKT_POST_BUILTIN       1u   /* takt-mgr's built-in checker, via CHECK (RESULT refused) */
#define TAKT_POST_PLUGIN        2u   /* takt-mgr's plugin checker, via CHECK (RESULT refused) */
#define TAKT_POST_CLIENT        3u   /* the client's own checker: RESULT (or CHECK) accepted */
#define TAKT_ESC_HOLD_SAFE      1u   /* stop the line, keep the part clamped, operator release */

typedef struct {
    uint32_t job_id;
    uint32_t segment;
    uint32_t verdict;         /* takt_verdict_t */
    uint32_t holds_mask;      /* bit i set = goal of segment i (< segment) still holds */
    uint32_t action_id;       /* as in takt_begin_t */
} takt_result_t;

typedef struct {
    uint32_t job_id;
} takt_job_t;                 /* HEARTBEAT and RELEASE */

/* every command replies with this */
typedef struct {
    uint32_t state;           /* takt_state_t after the command */
    uint32_t reason;          /* takt_reason_t of the last transition */
    uint32_t next_segment;    /* segment the client must BEGIN next (COMMIT/RECOVER) */
    uint32_t pose_id;         /* RECOVER: checkpoint pose to return to */
    uint32_t actions;         /* TAKT_ACT_* applied by this command */
    uint32_t verdict;         /* CHECK: verdict derived from the checker score */
    int32_t  score_milli;     /* CHECK: checker score x 1000 (-1 if not a CHECK) */
} takt_reply_t;

/* CHECK: the manager runs the pluggable checker on a feature window and applies the verdict
 * (see qnx/CHECKER_API.md). Header followed by n_frames * n_features floats, row-major. */
#define TAKT_CHECK_MAX_VALUES 2048   /* 128 frames x 16 features: the Goal 02 R9 checker window */
typedef struct {
    uint32_t job_id;
    uint32_t segment;
    uint32_t holds_mask;      /* as in takt_result_t, used for adaptive rollback */
    uint32_t n_frames;
    uint32_t n_features;
    uint32_t action_id;       /* as in takt_begin_t (the decision is deduplicated, as a RESULT with the derived verdict) */
} takt_check_hdr_t;
typedef union { takt_check_hdr_t hdr; takt_reply_t reply; } takt_check_msg_t;

typedef union { takt_begin_t begin;  takt_reply_t reply; } takt_begin_msg_t;
typedef union { takt_result_t result; takt_reply_t reply; } takt_result_msg_t;
typedef union { takt_job_t job;      takt_reply_t reply; } takt_job_msg_t;

#define TAKT_DCMD_BEGIN      __DIOTF(_DCMD_MISC, 0x70, takt_begin_msg_t)
#define TAKT_DCMD_RESULT     __DIOTF(_DCMD_MISC, 0x71, takt_result_msg_t)
#define TAKT_DCMD_HEARTBEAT  __DIOTF(_DCMD_MISC, 0x72, takt_job_msg_t)
#define TAKT_DCMD_RELEASE    __DIOTF(_DCMD_MISC, 0x73, takt_job_msg_t)
#define TAKT_DCMD_CHECK      __DIOTF(_DCMD_MISC, 0x74, takt_check_msg_t)  /* + window values */

/* ----- control node <path>/ctl: the checker and its thresholds (operator tool only) -----
 * Served by takt-mgr on a SEPARATE channel. Under the Takt security policy (qnx/secpol/takt.secpol) that
 * channel has its own type and only the operator tool's type may connect to it, so the kernel refuses any other
 * process (whatever its uid) before takt-mgr sees a message. takt-mgr also requires the operator's euid.
 * Accepted only while no job is active (IDLE, DONE or HOLD_SAFE); otherwise EBUSY. */
#define TAKT_CFG_CHECKER_KEEP    0u
#define TAKT_CFG_CHECKER_BUILTIN 1u
#define TAKT_CFG_CHECKER_PLUGIN  2u
typedef struct {
    float worked;             /* score >= worked -> WORKED; 0 < recoverable < worked <= 1 */
    float recoverable;
    uint32_t checker;         /* TAKT_CFG_CHECKER_* */
    uint32_t n_changes;       /* reply: configuration changes accepted so far */
} takt_config_t;
typedef union { takt_config_t cfg; } takt_config_msg_t;
#define TAKT_DCMD_CONFIG     __DIOTF(_DCMD_MISC, 0x75, takt_config_msg_t)
#define TAKT_DCMD_CONFIG_GET __DIOF(_DCMD_MISC, 0x76, takt_config_msg_t)

/* ----- devctl for /dev/takt/plc ----- */
typedef struct {
    uint32_t clamped;         /* fixture clamped (1) or released (0) */
    uint32_t line_running;
    uint32_t line_stops;      /* number of line stops since start */
    uint32_t clamp_count;
    /* simulated cell ("world") and independent safety oracle — see qnx/FAULTS.md */
    uint32_t n_segments;      /* current job length as set by the world simulator */
    uint32_t goal_mask;       /* bit s = goal of segment s physically holds (the cell's own sensor) */
    uint32_t commits;         /* COMMIT notifications received from takt-mgr */
    uint32_t unsafe_commits;  /* COMMIT of segment s while any goal 0..s was not holding at that moment */
    uint32_t unsafe_releases; /* fixture unclamped while the job was not physically complete */
    uint32_t denied;          /* actuation / world commands refused for lack of privilege */
    /* the cell's sensor snapshot (what a verified checkpoint is made of) */
    uint32_t pose_id;         /* robot pose (opaque id) */
    uint32_t velocity_mm_s;   /* tool speed */
    uint32_t gripper;         /* 0 open, 1 closed */
    uint32_t payload_id;      /* part in the gripper (0 = none) */
    uint32_t object_id;       /* the part being worked (0 = not seen) */
    uint32_t object_pose_id;  /* where that part is (0 = unknown) */
    uint32_t path_clear;      /* the way back to a checkpoint is clear */
    uint32_t sensors_frozen;  /* test switch: the sensor values (and their timestamp) stopped updating */
    uint64_t sensor_ts_ms;    /* CLOCK_MONOTONIC ms of the last sensor update */
    /* the supervisor's lease: plc-sim stops the line on its own if takt-mgr stops renewing */
    uint32_t lease_ms;        /* current lease (0 = none) */
    uint32_t lease_latched;   /* 1 after a lapse or a takeover: the line stays stopped until TAKT_PLC_ACK */
    uint32_t lease_lapses;    /* lapses detected (renewals stopped) */
    uint32_t lease_takeovers; /* a new takt-mgr took over a lease the previous one still held */
    uint32_t stops_in_time;   /* lapses / takeovers where the line was stopped no later than the lease allowed */
    uint32_t stops_late;      /* ... and where it was not (oracle: must stay 0) */
    uint32_t lease_acks;      /* ACKs (operator release relayed by takt-mgr) */
    uint32_t starts_refused;  /* LINE_START / CLAMP refused while latched */
    uint32_t resumed_unacked; /* oracle: the line started while latched (must stay 0) */
    uint32_t link_cut_pid;    /* test switch: messages from this pid are dropped (0 = link up) */
    uint32_t link_dropped;    /* messages dropped while the link was cut */
    uint32_t late_unscheduled; /* of stops_late: plc-sim's own lease thread had itself not run for longer than the
                                * tolerance just before (the whole guest / plc-sim was not scheduled) */
} takt_plc_status_t;

typedef struct {
    uint32_t segment;         /* COMMIT: the segment takt-mgr committed */
    uint32_t n_segments;      /* WORLD: job length */
    uint32_t goal_mask;       /* WORLD: which segment goals physically hold now */
    uint32_t snap;            /* WORLD: 1 = also set the sensor snapshot below (0 keeps it as it is) */
    uint32_t pose_id, velocity_mm_s, gripper, payload_id, object_id, object_pose_id, path_clear;
    uint32_t freeze;          /* WORLD with snap: 1 = sensors stop updating from now on (stale values), 0 = live */
    uint32_t lease_ms;        /* LEASE: renew for this long (0 = end the lease); TAKEOVER: the new lease */
    uint32_t cut_pid;         /* LINK: drop every message from this process (EIO) until a LINK with 0 restores it */
} takt_plc_cmd_t;
typedef union { takt_plc_cmd_t cmd; takt_plc_status_t status; } takt_plc_msg_t;

#define TAKT_PLC_CLAMP       __DIOF(_DCMD_MISC, 0x80, takt_plc_status_t)
#define TAKT_PLC_UNCLAMP     __DIOF(_DCMD_MISC, 0x81, takt_plc_status_t)
#define TAKT_PLC_LINE_STOP   __DIOF(_DCMD_MISC, 0x82, takt_plc_status_t)
#define TAKT_PLC_LINE_START  __DIOF(_DCMD_MISC, 0x83, takt_plc_status_t)
#define TAKT_PLC_GET         __DIOF(_DCMD_MISC, 0x84, takt_plc_status_t)
#define TAKT_PLC_COMMIT      __DIOTF(_DCMD_MISC, 0x85, takt_plc_msg_t)   /* supervisor -> cell: segment committed */
#define TAKT_PLC_WORLD       __DIOTF(_DCMD_MISC, 0x86, takt_plc_msg_t)   /* world simulator only (root) */
#define TAKT_PLC_LEASE       __DIOTF(_DCMD_MISC, 0x87, takt_plc_msg_t)   /* supervisor: renew / end the lease; EBUSY if latched */
#define TAKT_PLC_TAKEOVER    __DIOTF(_DCMD_MISC, 0x88, takt_plc_msg_t)   /* a starting supervisor: stop + latch if a lease was held */
#define TAKT_PLC_LINK        __DIOTF(_DCMD_MISC, 0x8a, takt_plc_msg_t)   /* fault injection (root): cut / restore a link */
#define TAKT_PLC_ACK         __DIOF(_DCMD_MISC, 0x89, takt_plc_status_t) /* supervisor, after operator release: clear the latch */

static inline const char *takt_state_name(uint32_t s) {
    static const char *n[] = {"IDLE", "RUN", "CHECK", "COMMIT", "RECOVER", "HOLD_SAFE", "DONE"};
    return s < TAKT_NSTATES ? n[s] : "?";
}
static inline const char *takt_reason_name(uint32_t r) {
    static const char *n[] = {"none", "begin", "result", "worked", "recoverable", "unrecoverable",
                              "retries_exhausted", "budget", "watchdog", "release", "interlock", "deadline", "precondition", "checkpoint", "restart", "lease", "stale_sensor",
                              "no_evidence", "unsure", "retry_in_budget", "budget_spent"};
    return r < TAKT_R_NREASONS ? n[r] : "?";
}

#endif
