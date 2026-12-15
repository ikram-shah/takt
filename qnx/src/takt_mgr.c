/* takt_mgr.c — /dev/takt resource manager. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 *
 *  - read (`cat /dev/takt`): live supervisor state, counters and the last transitions
 *  - devctl: TAKT_DCMD_BEGIN / RESULT / HEARTBEAT / RELEASE / CHECK (see takt_proto.h)
 *  - CHECK runs the pluggable checker (feature window -> score -> verdict), see CHECKER_API.md
 *  - watchdog: timer_create(CLOCK_MONOTONIC) delivering a SIGEV_PULSE to our own channel every tick;
 *    the pulse handler runs takt_tick(), which forces HOLD_SAFE when heartbeats stop or the job's
 *    cycle budget runs out
 *  - PLC side effects (clamp / unclamp / line stop / line start) go to /dev/takt/plc when present
 *  - every transition is logged to slog2 (buffer set "takt"; read with `slog2info -b takt`)
 *  - after start-up all procmgr abilities are denied and locked; a pathspace attach probe checks it
 *
 *  - RELEASE is accepted only from the operator's credentials (client euid, default 0), unless -A
 *  - per-step trace: one hash-chained JSON line per supervisor step and per job outcome, appended to
 *    -T <file> (default /data/takt/<cell>.jsonl, "-T none" disables). The file is opened append-only before
 *    abilities are dropped; clients cannot write it. `cat /dev/takt` publishes the head hash and record count.
 *  - -I interlock: a WORKED verdict is applied only if the cell's own goal sensor (plc-sim goal_mask) agrees;
 *    otherwise RUN -> CHECK -> HOLD_SAFE (reason interlock). Every COMMIT is reported to the PLC.
 *  - control node <path>/ctl (TAKT_DCMD_CONFIG): thresholds and checker selection, operator euid only, no active
 *    job. It is served on a SEPARATE channel (own dispatch + thread) so a security policy can give that channel its
 *    own type and let the kernel refuse every other process (qnx/secpol/takt.secpol). Each change is a trace record.
 *  - security policy: paths are attached with secpol_resmgr_attach() (identical to resmgr_attach() without a
 *    policy); after set-up takt-mgr calls secpol_transition_type() to its policy's "run" type. With no policy in
 *    force it falls back to denying and locking every procmgr ability itself.
 *    (SDP 8.0 docs: com.qnx.doc.security.system/topic/secpol_resmgr_attach.html, secpol_language.html)
 * usage: takt-mgr [-v] [-t tick_ms] [-P watchdog_prio] [-c checker.so] [-C config] [-W worked] [-R recoverable]
 *                 [-d path] [-I] [-A] [-O operator_uid] [-k]
 *        -P: priority of the watchdog pulse (default 21, above normal-priority work; 0 = inherit from the
 *            creating thread, i.e. no boost — used only as a negative control)
 *        -U uid: after set-up run as this uid (it then needs plc-sim -S uid to actuate): a root client of another
 *            type cannot signal it, because signalling another uid needs an ability the AI's type is not given
 *        -L ms: lease plc-sim must see renewed while a job is active (default 1000, 0 = off). If takt-mgr dies or
 *            freezes, plc-sim stops the line itself and latches. A starting takt-mgr takes the lease over; if the cell
 *            was mid-job it starts in HOLD_SAFE (reason restart) and never resumes until the operator releases it.
 *        (-k keeps abilities, for debugging only)
 */
#include <errno.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <devctl.h>
#include <sys/iofunc.h>   /* before dispatch.h so RESMGR_OCB_T is iofunc_ocb_t */
#include <sys/dispatch.h>
#include <sys/neutrino.h>
#include <sys/procmgr.h>
#include <sys/slog2.h>
#include <math.h>
#include <pthread.h>
#include <secpol/secpol.h>
#include "takt_core.h"
#include "takt_checker.h"
#include "takt_trace.h"
_Static_assert(sizeof(takt_check_hdr_t) + TAKT_CHECK_MAX_VALUES * sizeof(float) <= 16384,
               "a full CHECK window must fit in msg_max_size");
#include <libgen.h>
#include <sys/stat.h>

static takt_core_t core;
static resmgr_connect_funcs_t connect_funcs;
static resmgr_io_funcs_t io_funcs;
static iofunc_attr_t attr;
static slog2_buffer_t slog;
static int verbose;
static int plc_fd = -1;
static char takt_path[128] = TAKT_PATH, plc_path[160] = TAKT_PLC_PATH;
static int interlock, allow_any_release, run_uid = -1;
static uid_t operator_uid = 0;
static uint32_t n_interlock_holds, n_release_denied;
static takt_trace_t trace;
static int trace_on;
static char trace_path[192];
static uint32_t trace_step_no, trace_errors;

/* In-memory copy of the record, served read-only at <path>/trace on the CONTROL channel. Under the Takt policy only
 * operator types may connect to that channel, so this copy cannot be touched by the AI even if it can reach the
 * filesystem that holds the file (qnx/SECPOL.md "Inherited connections"). Comparing it with the file shows any edit. */
#define TRACE_MIRROR_MAX (64u << 20)
static char *mirror;
static size_t mirror_len, mirror_cap;
static int mirror_full;
static void mirror_add(const char *p, size_t n) {
    if (mirror_full) return;
    if (mirror_len + n > TRACE_MIRROR_MAX) { mirror_full = 1; return; }
    if (mirror_len + n > mirror_cap) {
        size_t c = mirror_cap ? mirror_cap : 1u << 20;
        while (c < mirror_len + n) c *= 2;
        char *m = realloc(mirror, c);
        if (!m) { mirror_full = 1; return; }
        mirror = m; mirror_cap = c;
    }
    memcpy(mirror + mirror_len, p, n);
    mirror_len += n;
}
/* ---- trace writer: the decision path never waits for the disk ----
 * trace_put() (under the big lock) formats the record, advances the chain and appends it to the in-memory copy.
 * A separate thread writes the copy to the file, outside the big lock. If the filesystem stalls, only that thread
 * blocks: commands, the watchdog and the served copy keep working (the stall study found the guest's devb driver
 * can deadlock; experiments/evidence/stall_study/). If the copy is full (64 MiB), records are written synchronously
 * as before. */
static pthread_mutex_t mlock = PTHREAD_MUTEX_INITIALIZER;   /* mirror / mirror_len / written */
static pthread_cond_t mcond = PTHREAD_COND_INITIALIZER;
static size_t written;                                       /* bytes of the mirror already in the file */
static void *trace_writer(void *arg) {
    (void)arg;
    static char chunk[1 << 16];
    for (;;) {
        pthread_mutex_lock(&mlock);
        while (written >= mirror_len) pthread_cond_wait(&mcond, &mlock);
        size_t n = mirror_len - written;
        if (n > sizeof chunk) n = sizeof chunk;
        memcpy(chunk, mirror + written, n);
        pthread_mutex_unlock(&mlock);
        ssize_t k = write(trace.fd, chunk, n);   /* may block on a stalled disk: only this thread waits */
        pthread_mutex_lock(&mlock);
        if (k > 0) written += (size_t)k; else trace_errors++;
        pthread_mutex_unlock(&mlock);
        if (k <= 0) sleep(1);
    }
    return NULL;
}
static void drain_then_write(const char *line, size_t n) {   /* copy full: keep file order, then write directly */
    for (;;) {
        pthread_mutex_lock(&mlock);
        int done = written >= mirror_len;
        pthread_mutex_unlock(&mlock);
        if (done) break;
        usleep(10000);
    }
    if (write(trace.fd, line, n) != (ssize_t)n) trace_errors++;
}
static void trace_put(const takt_trace_rec_t *r) {
    pthread_mutex_lock(&mlock);
    if (takt_trace_next(&trace, r) != 0) { trace_errors++; pthread_mutex_unlock(&mlock); return; }
    if (!mirror_full) mirror_add(trace.last, (size_t)trace.last_len);
    if (!mirror_full) {   /* queued: the writer thread puts it in the file */
        pthread_cond_signal(&mcond);
        pthread_mutex_unlock(&mlock);
        return;
    }
    char line[TAKT_TRACE_LINE_MAX];   /* beyond the 64 MiB copy: synchronous (documented in TRACE.md) */
    size_t n = (size_t)trace.last_len;
    memcpy(line, trace.last, n);
    pthread_mutex_unlock(&mlock);
    drain_then_write(line, n);
}

/* one record per supervisor step (+ one per job outcome); called after every successful command / tick */
static void trace_after(const char *ev, int verdict, int score, takt_state_t before) {
    static const char *VN[] = {"WORKED", "RECOVERABLE", "FAILED", "UNSURE", "NO_EVIDENCE"};
    if (!trace_on) return;
    takt_state_t now = core.state;
    int is_check = !strcmp(ev, "check") || !strcmp(ev, "result");
    if (now == before && !is_check) return;               /* heartbeats etc. that changed nothing */
    if (!strcmp(ev, "heartbeat"))                         /* a heartbeat changes state only via budget or deadline */
        ev = core.reason == TAKT_R_DEADLINE ? "deadline" : "budget";
    if (before == TAKT_IDLE && now != TAKT_IDLE) trace_step_no = 0;   /* a new job */
    const char *action = now == TAKT_RUN ? "run" : now == TAKT_COMMIT ? "commit" : now == TAKT_DONE ? "done"
                       : now == TAKT_RECOVER ? "rollback" : now == TAKT_HOLD_SAFE ? "hold_safe"
                       : now == TAKT_IDLE ? "release" : "";
    int to = (now == TAKT_COMMIT || now == TAKT_RECOVER) ? (int)core.next_segment : -1;
    takt_trace_rec_t r = {core.job_id, trace_step_no++, core.segment, ev,
                          (verdict >= 0 && verdict <= TAKT_V_MAX) ? VN[verdict] : "", score, action, to,
                          takt_reason_name(core.reason), takt_state_name(now), ""};
    trace_put(&r);
    int was_final = before == TAKT_DONE || before == TAKT_HOLD_SAFE;
    int was_active = before == TAKT_RUN || before == TAKT_CHECK || before == TAKT_COMMIT || before == TAKT_RECOVER;
    const char *out = NULL;
    if ((now == TAKT_DONE || now == TAKT_HOLD_SAFE) && !was_final) out = now == TAKT_DONE ? "done" : "hold_safe";
    else if (now == TAKT_IDLE && was_active) out = "aborted";
    if (out) {
        takt_trace_rec_t o = {core.job_id, trace_step_no++, core.segment, "outcome", "", -1, "", -1,
                              takt_reason_name(core.reason), takt_state_name(now), out};
        trace_put(&o);
    }
}
static uint32_t plc_errors;
static uint32_t logged_transitions;
static char abilities_state[96] = "abilities=kept";
static char readbuf[4096];
static int readlen;
static const takt_checker_t *checker, *builtin_checker, *plugin_checker;
static void *checker_ctx, *builtin_ctx, *plugin_ctx;
/* one lock for all supervisor state: the main channel (devctl, read, watchdog pulse) and the control channel
 * are served by two threads */
static pthread_mutex_t big = PTHREAD_MUTEX_INITIALIZER;
static char ctl_path[160];
static uint32_t n_config, n_config_denied, n_config_rejected;
static char policy_state[64] = "secpol=off";
/* policy permissions (class takt { release configure }), checked against the client's kernel-assigned type;
 * NULL when no policy is in force, in which case only the euid rule applies */
static secpol_permission_t *perm_release, *perm_configure, *perm_result;
static uint32_t my_type;
static uint32_t n_policy_denied, n_result_refused;
/* 0: no policy in force; 1: policy in force, takt-mgr runs as its policy type; 2: a policy is loaded but the type
 * switch failed (fail closed: every policy-checked request is refused) */
static int policy_mode;
static int policy_allows(resmgr_context_t *ctp, secpol_permission_t *perm) {
    if (policy_mode == 1) return perm && secpol_check_permission(&ctp->info, my_type, perm) == 0;
    return policy_mode == 0;   /* no policy at all: RELEASE / CONFIG fall back to the operator-uid rule alone */
}
/* RESULT (a verdict handed to takt-mgr from outside) is accepted only from the checker's own policy type
 * (takt:result, held by takt_checker_t). Fail closed: no policy, a failed type switch, or a policy without the
 * permission all refuse, so the AI can never hand Takt its own verdict. */
static int result_sender_allowed(resmgr_context_t *ctp) {
    return policy_mode == 1 && perm_result && secpol_check_permission(&ctp->info, my_type, perm_result) == 0;
}
static takt_thresholds_t thresholds = TAKT_DEFAULT_THRESHOLDS;
static uint32_t n_checks;
static int32_t last_score_milli = -1;
static int wd_prio = 21;

static uint64_t now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000u + (uint64_t)ts.tv_nsec / 1000000u;
}

static void logf_(const char *fmt, ...) {
    char line[256];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(line, sizeof line, fmt, ap);
    va_end(ap);
    if (slog) slog2c(slog, 0, SLOG2_INFO, line);
    if (verbose) fprintf(stderr, "takt-mgr: %s\n", line);
}

/* log every transition the core made since the last call */
static void log_transitions(void) {
    for (; logged_transitions < core.n_transitions; logged_transitions++) {
        const takt_transition_t *t = &core.hist[logged_transitions % TAKT_HIST];
        logf_("job %u seg %u: %s->%s (%s)", core.job_id, t->segment, takt_state_name(t->from),
              takt_state_name(t->to), takt_reason_name(t->reason));
    }
}

static int plc_devctl(int dcmd, void *buf, size_t n, const char *what) {
    if (plc_fd < 0) plc_fd = open(plc_path, O_RDWR);
    if (plc_fd < 0) {
        plc_errors++;
        logf_("plc %s: %s not available (%s)", what, plc_path, strerror(errno));
        return errno ? errno : EIO;
    }
    int rc = devctl(plc_fd, dcmd, buf, n, NULL);
    if (rc != EOK) {
        plc_errors++;
        logf_("plc %s failed: %s", what, strerror(rc));
        close(plc_fd);
        plc_fd = -1;
    }
    return rc;
}

static void plc_cmd(int dcmd, const char *what) {
    takt_plc_status_t st;
    if (plc_devctl(dcmd, &st, sizeof st, what) == EOK)
        logf_("plc %s ok (clamped=%u line_running=%u line_stops=%u)", what, st.clamped, st.line_running,
              st.line_stops);
}

static void plc_commit(uint32_t seg) {
    takt_plc_msg_t m;
    memset(&m, 0, sizeof m);
    m.cmd.segment = seg;
    if (plc_devctl(TAKT_PLC_COMMIT, &m, sizeof m, "commit") == EOK) logf_("plc commit seg %u ok", seg);
}

static int client_euid(resmgr_context_t *ctp, uid_t *euid) {
    struct _client_info *ci = NULL;
    if (iofunc_client_info_ext(ctp, 0, &ci, 0) != EOK || !ci) return -1;
    *euid = ci->cred.euid;
    iofunc_client_info_ext_free(&ci);
    return 0;
}

/* read the cell's sensors from plc-sim and hand them to the core for the next BEGIN / verdict */
static void observe_cell(void) {
    takt_plc_status_t ps;
    takt_cell_t k;
    memset(&k, 0, sizeof k);
    if (plc_devctl(TAKT_PLC_GET, &ps, sizeof ps, "sensors") == EOK) {
        k.valid = 1; k.goal_mask = ps.goal_mask; k.pose_id = ps.pose_id; k.velocity_mm_s = ps.velocity_mm_s;
        k.gripper = ps.gripper; k.payload_id = ps.payload_id; k.object_id = ps.object_id;
        k.object_pose_id = ps.object_pose_id; k.path_clear = ps.path_clear; k.sensor_ts_ms = ps.sensor_ts_ms;
    }
    takt_observe(&core, &k);
}

/* apply a verdict: interlock first (if enabled), then the state machine; report commits to the PLC */
static int decide(const takt_result_t *r, uint64_t now, takt_reply_t *reply) {
    if (interlock && r->verdict == TAKT_V_WORKED && core.state == TAKT_RUN && r->job_id == core.job_id &&
        r->segment == core.segment) {
        takt_plc_status_t ps;
        /* committing segment s claims the whole chain 0..s is done: every one of those goals must still hold */
        uint32_t need = r->segment >= 31 ? 0xffffffffu : ((1u << (r->segment + 1)) - 1u);
        int agrees = plc_devctl(TAKT_PLC_GET, &ps, sizeof ps, "sensor") == EOK && r->segment < 32 &&
                     (ps.goal_mask & need) == need;
        if (!agrees) {   /* sensor says not done (or cannot be read): do not commit */
            n_interlock_holds++;
            logf_("interlock: job %u seg %u checker says WORKED, cell sensor disagrees -> HOLD_SAFE", r->job_id,
                  r->segment);
            return takt_interlock_hold(&core, r->job_id, r->segment, now, reply);
        }
    }
    if (core.state == TAKT_RUN) {
        /* every verdict: the evidence must be fresh (stale_sensor); a failure: the checkpoint check before RECOVER */
        observe_cell();
        now = now_ms();   /* after the reading: plc-sim stamps it later than the caller's now */
    }
    int rc = takt_result(&core, r, now, reply);
    if (rc == EOK && reply->state == TAKT_HOLD_SAFE && reply->reason == TAKT_R_CHECKPOINT)
        logf_("RECOVER refused: job %u seg %u: checkpoint not complete, fresh, at rest and consistent", r->job_id, r->segment);
    if (rc == EOK && (reply->state == TAKT_COMMIT || reply->state == TAKT_DONE)) plc_commit(r->segment);
    return rc;
}

/* ---- lease: plc-sim's dead-man switch on this process ---- */
static uint32_t lease_ms = 1000;
static int lease_held;
static uint32_t n_lease_lapsed;
static int core_active(void) {
    return core.state == TAKT_RUN || core.state == TAKT_CHECK || core.state == TAKT_COMMIT || core.state == TAKT_RECOVER;
}
/* renew while a job is active, end it otherwise; EBUSY = it lapsed while we were not running: hold safe */
static void lease_sync(void) {
    if (!lease_ms) return;
    int want = core_active();
    if (!want && !lease_held) return;
    takt_plc_msg_t m;
    memset(&m, 0, sizeof m);
    m.cmd.lease_ms = want ? lease_ms : 0;
    int rc = plc_devctl(TAKT_PLC_LEASE, &m, sizeof m, "lease");
    if (rc == EBUSY) {
        lease_held = 0;
        n_lease_lapsed++;
        takt_state_t before = core.state;
        uint32_t act = takt_force_hold(&core, TAKT_R_LEASE);
        logf_("lease lapsed (this process was not running): plc-sim stopped the line; HOLD_SAFE until operator release");
        trace_after("lease", -1, -1, before);
        log_transitions();
        if (act & TAKT_ACT_LINE_STOP) plc_cmd(TAKT_PLC_LINE_STOP, "line-stop");
    } else if (rc == EOK) {
        lease_held = want;
    } else if (want) {   /* no renewal reached plc-sim (link lost): stop deciding; plc-sim stops the line itself */
        lease_held = 0;
        n_lease_lapsed++;
        takt_state_t before = core.state;
        uint32_t act = takt_force_hold(&core, TAKT_R_LEASE);
        logf_("lease renewal failed (%s): link to plc-sim lost; HOLD_SAFE until operator release", strerror(rc));
        trace_after("lease", -1, -1, before);
        log_transitions();
        if (act & TAKT_ACT_LINE_STOP) plc_cmd(TAKT_PLC_LINE_STOP, "line-stop");   /* best effort */
    }
}

static void apply(uint32_t actions) {
    log_transitions();
    if (actions & TAKT_ACT_CLAMP) plc_cmd(TAKT_PLC_CLAMP, "clamp");
    lease_sync();   /* a job that just started takes the lease before it moves; one that ended gives it back */
    if (actions & TAKT_ACT_LINE_STOP) plc_cmd(TAKT_PLC_LINE_STOP, "line-stop");
    if (actions & TAKT_ACT_UNCLAMP) plc_cmd(TAKT_PLC_UNCLAMP, "unclamp");
    if (actions & TAKT_ACT_LINE_START) {   /* operator release: first clear a lapsed-lease latch, then start */
        plc_cmd(TAKT_PLC_ACK, "ack");
        plc_cmd(TAKT_PLC_LINE_START, "line-start");
    }
}

/* ---------- read: live state ---------- */
static int io_read(resmgr_context_t *ctp, io_read_t *msg, RESMGR_OCB_T *ocb) {
    int status = iofunc_read_verify(ctp, msg, ocb, NULL);
    if (status != EOK) return status;
    if ((msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE) return ENOSYS;

    if (ocb->offset == 0) {   /* fresh snapshot for every read from the start */
        readlen = takt_format(&core, now_ms(), readbuf, sizeof readbuf);
        readlen += snprintf(readbuf + readlen, sizeof readbuf - (size_t)readlen, "checker=%s thresholds=%.2f/%.2f checks=%u last_score_milli=%d\n"
                            "%s plc_errors=%u watchdog_prio=%d pid=%d lease_ms=%u lease_lapsed=%u\n"
                            "interlock=%s interlock_holds=%u release=%s release_denied=%u result_refused=%u\n"
                            "%s ctl=%s config_changes=%u config_denied=%u config_rejected=%u policy_denied=%u\n", checker->name, (double)thresholds.worked,
                            (double)thresholds.recoverable, n_checks, (int)last_score_milli, abilities_state,
                            plc_errors, wd_prio, (int)getpid(), lease_ms, n_lease_lapsed, interlock ? "on" : "off", n_interlock_holds,
                            allow_any_release ? "any" : "operator-only", n_release_denied, n_result_refused,
                            policy_state, ctl_path, n_config, n_config_denied, n_config_rejected, n_policy_denied);
        readlen += snprintf(readbuf + readlen, sizeof readbuf - (size_t)readlen,
                            "trace=%s records=%llu head=%s trace_errors=%u\n", trace_on ? trace_path : "off",
                            (unsigned long long)trace.seq, trace_on ? trace.prev : "-", trace_errors);
        if (readlen >= (int)sizeof readbuf) readlen = (int)sizeof readbuf - 1;
    }
    size_t nbytes = 0;
    if (ocb->offset < readlen) {
        nbytes = (size_t)(readlen - ocb->offset);
        if (nbytes > msg->i.nbytes) nbytes = msg->i.nbytes;
    }
    _IO_SET_READ_NBYTES(ctp, nbytes);
    if (nbytes == 0) return _RESMGR_NPARTS(0);
    SETIOV(ctp->iov, readbuf + ocb->offset, nbytes);
    ocb->offset += (off_t)nbytes;
    ocb->attr->flags |= IOFUNC_ATTR_ATIME;
    return _RESMGR_NPARTS(1);
}

/* ---------- devctl: BEGIN / RESULT / HEARTBEAT / RELEASE ---------- */
static int io_devctl(resmgr_context_t *ctp, io_devctl_t *msg, RESMGR_OCB_T *ocb) {
    int status = iofunc_devctl_default(ctp, msg, ocb);
    if (status != _RESMGR_DEFAULT) return status;

    void *data = _DEVCTL_DATA(msg->i);
    size_t in = msg->i.nbytes;
    takt_reply_t reply;
    int rc;
    uint64_t now = now_ms();
    if (lease_held) lease_sync();   /* frozen and resumed? learn that the lease lapsed before judging anything */
    takt_state_t before = core.state;
    const char *ev = "";
    int tverdict = -1, tscore = -1;

    switch (msg->i.dcmd) {
    case TAKT_DCMD_BEGIN: {
        if (in < sizeof(takt_begin_t)) return EINVAL;
        takt_begin_t b = ((takt_begin_msg_t *)data)->begin;
        /* the contract may name takt-mgr's checker: it must be the one loaded now */
        if ((b.post_checker == TAKT_POST_BUILTIN && checker != builtin_checker) ||
            (b.post_checker == TAKT_POST_PLUGIN && (!plugin_checker || checker != plugin_checker))) {
            logf_("BEGIN refused: contract names a checker that is not in use");
            return ENOENT;
        }
        observe_cell();   /* the precondition and this segment's checkpoint come from the cell's own sensors */
        now = now_ms();   /* after the reading, so its timestamp is never in the future of now */
        rc = takt_begin(&core, &b, now, &reply);
        ev = "begin";
        break;
    }
    case TAKT_DCMD_RESULT: {
        if (in < sizeof(takt_result_t)) return EINVAL;
        takt_result_t r = ((takt_result_msg_t *)data)->result;
        ev = "result";
        if (!result_sender_allowed(ctp)) {   /* before anything else: an unauthorised verdict is not even looked at */
            static const char *VN[] = {"WORKED", "RECOVERABLE", "FAILED", "UNSURE", "NO_EVIDENCE"};
            n_result_refused++;
            takt_trace_rec_t t = {r.job_id, trace_step_no++, r.segment, "result", r.verdict <= TAKT_V_MAX ? VN[r.verdict] : "",
                                  -1, "refused", -1, "not_authorised", takt_state_name(core.state), ""};
            trace_put(&t);
            logf_("RESULT refused (not_authorised): job %u seg %u: only the checker's policy type may send a verdict",
                  r.job_id, r.segment);
            return EPERM;
        }
        if ((rc = takt_result_repeat(&core, &r, &reply)) != 0) break;   /* a retransmit: answer, apply nothing */
        /* a client-reported verdict counts only if the segment's contract says the client judges it */
        if (core.state == TAKT_RUN && r.job_id == core.job_id && r.segment == core.segment &&
            takt_post_checker(&core) != TAKT_POST_CLIENT) {
            logf_("RESULT refused: job %u seg %u is judged by takt-mgr's checker (CHECK)", r.job_id, r.segment);
            return EPERM;
        }
        rc = decide(&r, now, &reply);
        tverdict = (int)r.verdict;
        break;
    }
    case TAKT_DCMD_HEARTBEAT:
        if (in < sizeof(takt_job_t)) return EINVAL;
        rc = takt_heartbeat(&core, ((takt_job_msg_t *)data)->job.job_id, now, &reply);
        ev = "heartbeat";
        break;
    case TAKT_DCMD_CHECK: {
        if (in < sizeof(takt_check_hdr_t)) return EINVAL;
        takt_check_hdr_t h = ((takt_check_msg_t *)data)->hdr;
        uint64_t nvals = (uint64_t)h.n_frames * h.n_features;
        if (nvals == 0 || nvals > TAKT_CHECK_MAX_VALUES || in < sizeof h + nvals * sizeof(float)) return EINVAL;
        if (core.state != TAKT_RUN && !h.action_id) return EPROTO;   /* do not run the model for a rejected command */
        static float win[TAKT_CHECK_MAX_VALUES];
        memcpy(win, (char *)data + sizeof h, (size_t)nvals * sizeof(float));
        takt_window_t w = {h.n_frames, h.n_features, win};
        float score = takt_checker_run(checker, checker_ctx, h.segment, &w);
        takt_result_t r = {h.job_id, h.segment, takt_verdict_from_score(score, &thresholds), h.holds_mask, h.action_id};
        ev = "check";
        if ((rc = takt_result_repeat(&core, &r, &reply)) != 0) break;   /* the cached reply carries verdict and score */
        rc = decide(&r, now, &reply);
        tverdict = (int)r.verdict;
        tscore = score == score ? (int32_t)(score * 1000.0f + 0.5f) : -1;   /* NaN: no evidence */
        if (rc == EOK) {
            n_checks++;
            reply.verdict = r.verdict;
            reply.score_milli = last_score_milli = score == score ? (int32_t)(score * 1000.0f + 0.5f) : -1;
            takt_action_note_reply(&core, h.action_id, &reply);
            logf_("check job %u seg %u: checker %s score_milli %d -> verdict %u", h.job_id, h.segment,
                  checker->name, (int)reply.score_milli, r.verdict);
        }
        break;
    }
    case TAKT_DCMD_RELEASE:
        if (in < sizeof(takt_job_t)) return EINVAL;
        if (!allow_any_release) {   /* only the operator may release a held cell or abort a job */
            uid_t euid;
            if (client_euid(ctp, &euid) != 0 || takt_release_permitted((uint32_t)euid, (uint32_t)operator_uid, 0) != EOK) {
                n_release_denied++;
                logf_("RELEASE refused: client is not the operator (uid %d)", (int)operator_uid);
                return EPERM;
            }
            if (!policy_allows(ctp, perm_release)) {   /* uid 0 is not enough: the client's type must hold it */
                n_release_denied++;
                n_policy_denied++;
                logf_("RELEASE refused by the security policy (client type lacks takt:release)");
                return EPERM;
            }
        }
        rc = takt_release(&core, ((takt_job_msg_t *)data)->job.job_id, now, &reply);
        ev = "release";
        break;
    default:
        return ENOSYS;
    }
    /* a repeated action id: the first reply goes back (devctl succeeds, dev_info = EALREADY); nothing is applied,
     * traced or sent to the PLC again */
    int repeat = rc == EALREADY;
    if (repeat) {
        logf_("%s: action id repeated: first reply returned, nothing applied", ev);
        rc = EOK;
    }
    if (rc != EOK) {
        logf_("devctl 0x%x rejected in %s: %s", msg->i.dcmd, takt_state_name(core.state), strerror(rc));
        return rc;
    }
    if (!repeat) {
        trace_after(ev, tverdict, tscore, before);
        apply(reply.actions);
    }

    memset(&msg->o, 0, sizeof(msg->o));
    memcpy(data, &reply, sizeof reply);
    msg->o.ret_val = repeat ? EALREADY : 0;
    msg->o.nbytes = sizeof reply;
    return _RESMGR_PTR(ctp, &msg->o, sizeof(msg->o) + sizeof reply);
}

/* ---------- control node: checker and thresholds (separate channel) ---------- */
static resmgr_connect_funcs_t ctl_connect_funcs;
static resmgr_io_funcs_t ctl_io_funcs;
static iofunc_attr_t ctl_attr;
static char ctl_readbuf[256];

static void config_now(takt_config_t *c) {
    memset(c, 0, sizeof *c);
    c->worked = thresholds.worked;
    c->recoverable = thresholds.recoverable;
    c->checker = checker == plugin_checker && plugin_checker ? TAKT_CFG_CHECKER_PLUGIN : TAKT_CFG_CHECKER_BUILTIN;
    c->n_changes = n_config;
}

static int ctl_read(resmgr_context_t *ctp, io_read_t *msg, RESMGR_OCB_T *ocb) {
    int status = iofunc_read_verify(ctp, msg, ocb, NULL);
    if (status != EOK) return status;
    if ((msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE) return ENOSYS;
    int n = snprintf(ctl_readbuf, sizeof ctl_readbuf,
                     "checker=%s worked=%.3f recoverable=%.3f plugin=%s config_changes=%u config_denied=%u config_rejected=%u\n",
                     checker->name, (double)thresholds.worked, (double)thresholds.recoverable,
                     plugin_checker ? plugin_checker->name : "none", n_config, n_config_denied, n_config_rejected);
    if (n >= (int)sizeof ctl_readbuf) n = (int)sizeof ctl_readbuf - 1;
    size_t nbytes = 0;
    if (ocb->offset < n) {
        nbytes = (size_t)(n - ocb->offset);
        if (nbytes > msg->i.nbytes) nbytes = msg->i.nbytes;
    }
    _IO_SET_READ_NBYTES(ctp, nbytes);
    if (nbytes == 0) return _RESMGR_NPARTS(0);
    SETIOV(ctp->iov, ctl_readbuf + ocb->offset, nbytes);
    ocb->offset += (off_t)nbytes;
    return _RESMGR_NPARTS(1);
}

static iofunc_attr_t trace_attr;
/* the copy is read-only for everyone, root included: refuse any open for writing (the 0400 mode alone does not stop
 * root, and there is no write handler anyway) */
static int trace_open(resmgr_context_t *ctp, io_open_t *msg, RESMGR_HANDLE_T *handle, void *extra) {
    if (msg->connect.ioflag & (_IO_FLAG_WR | O_TRUNC | O_APPEND)) return EROFS;
    return iofunc_open_default(ctp, msg, handle, extra);
}
static int trace_read(resmgr_context_t *ctp, io_read_t *msg, RESMGR_OCB_T *ocb) {
    int status = iofunc_read_verify(ctp, msg, ocb, NULL);
    if (status != EOK) return status;
    if ((msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE) return ENOSYS;
    size_t nbytes = 0;
    pthread_mutex_lock(&mlock);   /* (the copy only grows; the lock guards a realloc) */
    if ((size_t)ocb->offset < mirror_len) {
        nbytes = mirror_len - (size_t)ocb->offset;
        if (nbytes > msg->i.nbytes) nbytes = msg->i.nbytes;
    }
    _IO_SET_READ_NBYTES(ctp, nbytes);
    if (nbytes == 0) { pthread_mutex_unlock(&mlock); return _RESMGR_NPARTS(0); }
    int rc = MsgReply(ctp->rcvid, (long)nbytes, mirror + ocb->offset, nbytes);   /* reply before mirror can move */
    ocb->offset += (off_t)nbytes;
    pthread_mutex_unlock(&mlock);
    return rc == -1 ? errno : _RESMGR_NOREPLY;
}

/* validate a requested configuration; returns EOK or the errno to reply with */
static int config_check(const takt_config_t *c) {
    if (!isfinite(c->worked) || !isfinite(c->recoverable)) return EINVAL;
    if (!(c->recoverable > 0.0f && c->recoverable < c->worked && c->worked <= 1.0f)) return EINVAL;
    if (c->checker > TAKT_CFG_CHECKER_PLUGIN) return EINVAL;
    if (c->checker == TAKT_CFG_CHECKER_PLUGIN && !plugin_checker) return ENOENT;
    return EOK;
}

static int ctl_devctl(resmgr_context_t *ctp, io_devctl_t *msg, RESMGR_OCB_T *ocb) {
    int status = iofunc_devctl_default(ctp, msg, ocb);
    if (status != _RESMGR_DEFAULT) return status;
    void *data = _DEVCTL_DATA(msg->i);
    takt_config_t cur;
    switch (msg->i.dcmd) {
    case TAKT_DCMD_CONFIG_GET:
        break;
    case TAKT_DCMD_CONFIG: {
        if (msg->i.nbytes < sizeof(takt_config_t)) return EINVAL;
        uid_t euid;   /* Takt's own check; the kernel's channel rule (if a policy is loaded) came first */
        if (client_euid(ctp, &euid) != 0 || euid != operator_uid) {
            n_config_denied++;
            logf_("CONFIG refused: client is not the operator (uid %d)", (int)operator_uid);
            return EPERM;
        }
        if (!policy_allows(ctp, perm_configure)) {
            n_config_denied++;
            n_policy_denied++;
            logf_("CONFIG refused by the security policy (client type lacks takt:configure)");
            return EPERM;
        }
        takt_config_t c = ((takt_config_msg_t *)data)->cfg;
        int rc = config_check(&c);
        if (rc == EOK && !(core.state == TAKT_IDLE || core.state == TAKT_DONE || core.state == TAKT_HOLD_SAFE))
            rc = EBUSY;   /* never change the checker under a running job */
        if (rc != EOK) { n_config_rejected++; logf_("CONFIG rejected: %s", strerror(rc)); return rc; }
        thresholds.worked = c.worked;
        thresholds.recoverable = c.recoverable;
        if (c.checker == TAKT_CFG_CHECKER_BUILTIN) { checker = builtin_checker; checker_ctx = builtin_ctx; }
        else if (c.checker == TAKT_CFG_CHECKER_PLUGIN) { checker = plugin_checker; checker_ctx = plugin_ctx; }
        n_config++;
        logf_("CONFIG accepted: checker %s thresholds %.3f/%.3f (change %u)", checker->name,
              (double)thresholds.worked, (double)thresholds.recoverable, n_config);
        if (trace_on) {   /* config record: score_milli = worked x 1000, to = recoverable x 1000, reason = checker */
            takt_trace_rec_t r = {0, 0, 0, "config", "", (int)lroundf(thresholds.worked * 1000.0f), "config",
                                  (int)lroundf(thresholds.recoverable * 1000.0f), checker->name,
                                  takt_state_name(core.state), ""};
            trace_put(&r);
        }
        break;
    }
    default:
        return ENOSYS;
    }
    config_now(&cur);
    memset(&msg->o, 0, sizeof(msg->o));
    memcpy(data, &cur, sizeof cur);
    msg->o.nbytes = sizeof cur;
    return _RESMGR_PTR(ctp, &msg->o, sizeof(msg->o) + sizeof cur);
}

static int attach_path(dispatch_t *dpp, resmgr_attr_t *ra, const char *path, resmgr_connect_funcs_t *cf,
                       resmgr_io_funcs_t *iof, iofunc_attr_t *ia) {
    /* same as resmgr_attach() when no policy is loaded; with a policy, mount_point rules may set the owner/mode */
    return secpol_resmgr_attach(NULL, dpp, ra, path, _FTYPE_ANY, 0, cf, iof, ia, NULL);
}

static void *ctl_thread(void *arg) {
    dispatch_context_t *c = arg;
    for (;;) {
        if (dispatch_block(c) == NULL) {
            if (errno == EINTR) continue;
            logf_("ctl dispatch_block: %s", strerror(errno));
            return NULL;
        }
        pthread_mutex_lock(&big);
        dispatch_handler(c);
        pthread_mutex_unlock(&big);
    }
}

/* ---------- watchdog pulse ---------- */
static int watchdog_pulse(message_context_t *ctp, int code, unsigned flags, void *handle) {
    (void)ctp; (void)code; (void)flags; (void)handle;
    takt_state_t before = core.state;
    lease_sync();   /* renew first: if it lapsed while we were frozen, that is the reason we hold */
    uint32_t actions = takt_tick(&core, now_ms());
    if (core.state != before && core.reason != TAKT_R_LEASE) trace_after(takt_reason_name(core.reason), -1, -1, before);
    if (actions || core.n_transitions != logged_transitions) apply(actions);
    return 0;
}

static void pathspace_probe(dispatch_t *dpp, const char *who) {
    /* attaching another pathname needs PROCMGR_AID_PATHSPACE, which we must no longer hold */
    resmgr_attr_t ra;
    memset(&ra, 0, sizeof ra);
    int id = resmgr_attach(dpp, &ra, "/dev/takt-probe", _FTYPE_ANY, 0, &connect_funcs, &io_funcs, &attr);
    if (id == -1) {
        snprintf(abilities_state, sizeof abilities_state, "abilities=%s pathspace_probe=denied(%s)", who, strerror(errno));
    } else {
        resmgr_detach(dpp, id, 0);
        snprintf(abilities_state, sizeof abilities_state, "abilities=%s pathspace_probe=ALLOWED", who);
    }
    logf_("%s", abilities_state);
}

static void drop_abilities(dispatch_t *dpp) {
    /* With a security policy in force, switch to the policy's derived "run" type: from then on the kernel holds
     * this process to that type's abilities and channel rules, and it must not edit its abilities itself. */
    /* look the permissions up first; ENOTSUP = no policy in force */
    perm_release = secpol_get_permission(NULL, "takt", "release", SECPOL_PERM_STRICT);
    perm_configure = secpol_get_permission(NULL, "takt", "configure", SECPOL_PERM_STRICT);
    perm_result = secpol_get_permission(NULL, "takt", "result", SECPOL_PERM_STRICT);   /* NULL = refuse every RESULT */
    if (secpol_transition_type(NULL, NULL, 0) == 0) {
        policy_mode = 1;
        my_type = secpol_type_id();
        if (run_uid >= 0 && (setgid((gid_t)run_uid) != 0 || setuid((uid_t)run_uid) != 0))
            logf_("-U %d failed: %s", run_uid, strerror(errno));
        const char *tn = secpol_get_type_name(NULL, my_type);
        snprintf(policy_state, sizeof policy_state, "secpol=on type=%s perms=%s", tn ? tn : "?",
                 perm_release && perm_configure ? (perm_result ? "takt+result" : "takt") : "none");
        pathspace_probe(dpp, "policy");
        return;
    }
    int e = errno;
    perm_release = perm_configure = perm_result = NULL;   /* no transition: the checks would compare against a wrong type */
    policy_mode = e == ENOTSUP ? 0 : 2;   /* a policy is loaded but we could not switch: refuse, never skip the check */
    if (e == ENOTSUP) snprintf(policy_state, sizeof policy_state, "secpol=off");
    else snprintf(policy_state, sizeof policy_state, "secpol=on transition_failed(%s)", strerror(e));
    if (run_uid >= 0 && (setgid((gid_t)run_uid) != 0 || setuid((uid_t)run_uid) != 0))
        logf_("-U %d failed: %s", run_uid, strerror(errno));
    /* no policy (or no transition rule): deny every ability for root and non-root, and lock it so it cannot be regained */
    if (procmgr_ability(0, PROCMGR_ADN_ROOT | PROCMGR_ADN_NONROOT | PROCMGR_AOP_DENY | PROCMGR_AOP_LOCK |
                               PROCMGR_AID_EOL) != EOK) {
        snprintf(abilities_state, sizeof abilities_state, "abilities=drop_failed(%s)", strerror(errno));
        logf_("%s", abilities_state);
        return;
    }
    pathspace_probe(dpp, "dropped");
}

int main(int argc, char **argv) {
    int opt, tick_ms = 20, keep = 0;
    const char *plugin = NULL, *plugin_cfg = NULL;
    while ((opt = getopt(argc, argv, "vt:P:kc:C:W:R:d:IAO:T:U:L:")) != -1) {
        if (opt == 'v') verbose = 1;
        else if (opt == 't') tick_ms = atoi(optarg);
        else if (opt == 'P') wd_prio = atoi(optarg);
        else if (opt == 'd') snprintf(takt_path, sizeof takt_path, "%s", optarg);
        else if (opt == 'I') interlock = 1;
        else if (opt == 'T') snprintf(trace_path, sizeof trace_path, "%s", optarg);
        else if (opt == 'A') allow_any_release = 1;
        else if (opt == 'O') operator_uid = (uid_t)atoi(optarg);
        else if (opt == 'U') run_uid = atoi(optarg);
        else if (opt == 'L') lease_ms = (uint32_t)atoi(optarg);
        else if (opt == 'k') keep = 1;
        else if (opt == 'c') plugin = optarg;
        else if (opt == 'C') plugin_cfg = optarg;
        else if (opt == 'W') thresholds.worked = (float)atof(optarg);
        else if (opt == 'R') thresholds.recoverable = (float)atof(optarg);
        else {
            fprintf(stderr, "usage: %s [-v] [-t tick_ms] [-P watchdog_prio] [-c checker.so] [-C config] [-W worked] [-R recoverable] [-d path] [-I] [-A] [-O uid] [-T trace|none] [-U uid] [-L lease_ms] [-k]\n",
                    argv[0]);
            return 1;
        }
    }
    builtin_checker = takt_checker_builtin();
    if (builtin_checker->init && builtin_checker->init(&builtin_ctx, NULL) != 0) {
        fprintf(stderr, "takt-mgr: checker %s init failed\n", builtin_checker->name);
        return 1;
    }
    checker = builtin_checker;
    checker_ctx = builtin_ctx;
    if (plugin) {   /* loaded and initialised now, while we may still read files; selectable later via ctl */
        char err[256];
        const takt_checker_t *c = takt_checker_load(plugin, err, sizeof err);
        if (!c) { fprintf(stderr, "takt-mgr: checker %s: %s\n", plugin, err); return 1; }
        if (c->init && c->init(&plugin_ctx, plugin_cfg) != 0) {
            fprintf(stderr, "takt-mgr: checker %s init failed\n", c->name);
            return 1;
        }
        plugin_checker = checker = c;
        checker_ctx = plugin_ctx;
    }
    {   /* -W / -R must describe a usable operating point (the same rule the control node applies) */
        takt_config_t c0 = {thresholds.worked, thresholds.recoverable, TAKT_CFG_CHECKER_KEEP, 0};
        if (config_check(&c0) != EOK) {
            fprintf(stderr, "takt-mgr: thresholds must satisfy 0 < recoverable < worked <= 1\n");
            return 1;
        }
    }
    if (tick_ms < 1) tick_ms = 20;
    if (wd_prio < 0 || wd_prio > 63) wd_prio = 21;   /* stay in the non-privileged range */
    takt_init(&core);

    slog2_buffer_set_config_t cfg;
    memset(&cfg, 0, sizeof cfg);
    cfg.buffer_set_name = "takt";
    cfg.num_buffers = 1;
    cfg.verbosity_level = SLOG2_INFO;
    cfg.buffer_config[0].buffer_name = "takt";
    cfg.buffer_config[0].num_pages = 4;
    if (slog2_register(&cfg, &slog, 0) == -1) {
        slog = NULL;
        fprintf(stderr, "takt-mgr: slog2_register failed (%s); logging to stderr only\n", strerror(errno));
        verbose = 1;
    }

    dispatch_t *dpp = dispatch_create();
    if (!dpp) { perror("dispatch_create"); return 1; }

    iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &connect_funcs, _RESMGR_IO_NFUNCS, &io_funcs);
    io_funcs.read = io_read;
    io_funcs.devctl = io_devctl;
    iofunc_attr_init(&attr, S_IFCHR | 0666, NULL, NULL);

    resmgr_attr_t rattr;
    memset(&rattr, 0, sizeof rattr);
    rattr.nparts_max = 1;
    rattr.msg_max_size = 16384;  /* CHECK carries up to TAKT_CHECK_MAX_VALUES floats (8 KiB) + header */
    snprintf(plc_path, sizeof plc_path, "%s/plc", takt_path);
    if (attach_path(dpp, &rattr, takt_path, &connect_funcs, &io_funcs, &attr) == -1) {
        perror("resmgr_attach");
        return 1;
    }

    /* control node on its own channel (a second dispatch = a second channel), served by its own thread */
    dispatch_t *cdpp = dispatch_create();
    if (!cdpp) { perror("dispatch_create (ctl)"); return 1; }
    iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &ctl_connect_funcs, _RESMGR_IO_NFUNCS, &ctl_io_funcs);
    ctl_io_funcs.read = ctl_read;
    ctl_io_funcs.devctl = ctl_devctl;
    iofunc_attr_init(&ctl_attr, S_IFCHR | 0600, NULL, NULL);   /* owner root: file modes as a first line */
    ctl_attr.uid = 0;
    ctl_attr.gid = 0;
    resmgr_attr_t crattr;
    memset(&crattr, 0, sizeof crattr);
    crattr.nparts_max = 1;
    crattr.msg_max_size = 1024;
    snprintf(ctl_path, sizeof ctl_path, "%s/ctl", takt_path);
    if (attach_path(cdpp, &crattr, ctl_path, &ctl_connect_funcs, &ctl_io_funcs, &ctl_attr) == -1) {
        perror("resmgr_attach (ctl)");
        return 1;
    }
    dispatch_context_t *cctp = dispatch_context_alloc(cdpp);
    if (!cctp) { perror("dispatch_context_alloc (ctl)"); return 1; }

    /* watchdog: periodic timer -> pulse on our own channel -> watchdog_pulse() */
    int code = pulse_attach(dpp, MSG_FLAG_ALLOC_PULSE, 0, watchdog_pulse, NULL);
    if (code == -1) { perror("pulse_attach"); return 1; }
    int coid = message_connect(dpp, MSG_FLAG_SIDE_CHANNEL);
    if (coid == -1) { perror("message_connect"); return 1; }
    struct sigevent ev;
    /* the pulse carries its own priority: the thread that receives it runs at wd_prio while it handles
     * the tick, so work at normal priority (10) or a client at 15 cannot delay HOLD_SAFE */
    SIGEV_PULSE_INIT(&ev, coid, wd_prio > 0 ? wd_prio : SIGEV_PULSE_PRIO_INHERIT, code, 0);
    timer_t tid;
    if (timer_create(CLOCK_MONOTONIC, &ev, &tid) == -1) { perror("timer_create"); return 1; }
    struct itimerspec its;
    its.it_value.tv_sec = its.it_interval.tv_sec = tick_ms / 1000;
    its.it_value.tv_nsec = its.it_interval.tv_nsec = (long)(tick_ms % 1000) * 1000000L;
    if (timer_settime(tid, 0, &its, NULL) == -1) { perror("timer_settime"); return 1; }

    dispatch_context_t *ctp = dispatch_context_alloc(dpp);
    if (!ctp) { perror("dispatch_context_alloc"); return 1; }

    /* per-step trace: open append-only now, while we may still create files */
    if (strcmp(trace_path, "none") != 0) {
        if (!trace_path[0]) {
            char tmp[128];
            snprintf(tmp, sizeof tmp, "%s", takt_path);
            snprintf(trace_path, sizeof trace_path, "/data/takt/%s.jsonl", basename(tmp));
        }
        char dbuf[192], d[192];
        snprintf(dbuf, sizeof dbuf, "%s", trace_path);
        snprintf(d, sizeof d, "%s", dirname(dbuf));
        mkdir(d, 0755);   /* root-owned directory: clients cannot create, rename or delete files in it */
        int rc = takt_trace_open(&trace, trace_path, takt_path);
        if (rc != 0) { fprintf(stderr, "takt-mgr: trace %s: %s\n", trace_path, strerror(rc)); return 1; }
        if (run_uid >= 0) {
            /* -U: the record belongs to the supervisor's own uid, file 0600 in a 0700 directory. Root overriding
             * those modes needs the iofunc/exec and iofunc/read abilities, which the policy gives only to the operator
             * and the harness types, never to takt_ai_t: a root AI then cannot even enter the directory, whatever
             * connections it inherited (qnx/SECPOL.md). */
            if (fchown(trace.fd, (uid_t)run_uid, (gid_t)run_uid) != 0 || fchmod(trace.fd, 0600) != 0 ||
                chown(d, (uid_t)run_uid, (gid_t)run_uid) != 0 || chmod(d, 0700) != 0)
                fprintf(stderr, "takt-mgr: trace ownership for -U %d: %s\n", run_uid, strerror(errno));
        }
        trace_on = 1;
            {   /* the record's read-only copy, on the control channel; starts with what the file already holds */
                FILE *tf = fopen(trace_path, "r");
                if (tf) { char lb[TAKT_TRACE_LINE_MAX]; while (fgets(lb, sizeof lb, tf)) mirror_add(lb, strlen(lb)); fclose(tf); }
                written = mirror_len;   /* that part is already in the file */
                pthread_t wtid;
                if (pthread_create(&wtid, NULL, trace_writer, NULL) != 0) { perror("pthread_create (trace writer)"); return 1; }
        
            static resmgr_connect_funcs_t tcf;
            static resmgr_io_funcs_t tio;
            iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &tcf, _RESMGR_IO_NFUNCS, &tio);
            tio.read = trace_read;
            tcf.open = trace_open;
            tio.write = NULL;
            iofunc_attr_init(&trace_attr, S_IFREG | 0400, NULL, NULL);   /* read-only, root (file modes: first line) */
            char tpath[192];
            snprintf(tpath, sizeof tpath, "%s/trace", takt_path);
            if (attach_path(cdpp, &crattr, tpath, &tcf, &tio, &trace_attr) == -1) {
                perror("resmgr_attach (trace)");
                return 1;
            }
        }
    }
    if (lease_ms) {   /* take the lease over: if the previous takt-mgr left mid-job, start held (never auto-resume) */
        takt_plc_msg_t m;
        memset(&m, 0, sizeof m);
        if (plc_devctl(TAKT_PLC_TAKEOVER, &m, sizeof m, "takeover") == EOK && m.status.lease_latched) {
            takt_state_t before = core.state;
            takt_force_hold(&core, TAKT_R_RESTART);
            logf_("restart: the cell was mid-job when the previous takt-mgr left; HOLD_SAFE until operator release (job 0)");
            trace_after("restart", -1, -1, before);
            log_transitions();
        }
    }
    if (!keep) drop_abilities(dpp);
    pthread_t ctl_tid;
    if (pthread_create(&ctl_tid, NULL, ctl_thread, cctp) != 0) { perror("pthread_create (ctl)"); return 1; }
    logf_("started: %s, watchdog tick %d ms, watchdog prio %d, checker %s, interlock %s, trace %s, %s, %s", takt_path,
          tick_ms, wd_prio, checker->name, interlock ? "on" : "off", trace_on ? trace_path : "off", abilities_state,
          policy_state);

    for (;;) {
        if (dispatch_block(ctp) == NULL) {
            if (errno == EINTR) continue;
            perror("dispatch_block");
            return 1;
        }
        pthread_mutex_lock(&big);
        dispatch_handler(ctp);
        pthread_mutex_unlock(&big);
    }
}
