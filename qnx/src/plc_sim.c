/* plc_sim.c — simulated cell PLC at /dev/takt/plc. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 *  - fixture clamp / release, line run / stop, line-stop counter
 *  - devctl: TAKT_PLC_CLAMP / UNCLAMP / LINE_STOP / LINE_START / GET / COMMIT / WORLD
 *  - read (`cat /dev/takt/plc`): one status line
 *
 * Privilege (QNX client credentials, read from each message with iofunc_client_info_ext):
 *   actuation (CLAMP, UNCLAMP, LINE_STOP, LINE_START, COMMIT) needs euid 0 (the supervisor), unless -A;
 *   WORLD (the simulated physical outcome) always needs euid 0; GET is open to everyone.
 *
 * Independent safety oracle (used by the fault campaign, qnx/FAULTS.md): the WORLD command sets which segment
 * goals physically hold. The PLC then counts, on its own:
 *   unsafe_commits   COMMIT of segment s while any goal 0..s does not hold at that moment;
 *   unsafe_releases  UNCLAMP of a clamped fixture while not every goal of the job holds.
 * Lease (the supervisor's dead-man switch): while a job is active takt-mgr renews a lease (TAKT_PLC_LEASE) on every
 * watchdog tick. A thread of plc-sim's own, at priority 25, checks it every 5 ms: if takt-mgr stops renewing (killed,
 * frozen), plc-sim stops the line by itself and latches the stop. While latched it refuses LINE_START and CLAMP, and
 * a renewal gets EBUSY. A LINE_STOP (the supervisor entering HOLD_SAFE) latches the same way. Only TAKT_PLC_ACK (sent by takt-mgr after the operator's RELEASE) clears it. A starting takt-mgr
 * sends TAKT_PLC_TAKEOVER: if the previous one still held a lease, the line is stopped and latched at once.
 * Link fault (test switch, root): TAKT_PLC_LINK cut_pid=P drops every message from process P (EIO) until cut_pid=0.
 * Oracles: stops_in_time / stops_late (was the line stopped no later than the lease allowed), resumed_unacked (the line
 * ran while latched).
 * usage: plc-sim [-v] [-k] [-A] [-d path]   (-k keep procmgr abilities, -A allow actuation from any user)
 */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <sched.h>
#include <time.h>
#include <unistd.h>
#include <devctl.h>
#include <sys/iofunc.h>   /* before dispatch.h so RESMGR_OCB_T is iofunc_ocb_t */
#include <sys/dispatch.h>
#include <sys/procmgr.h>
#include <secpol/secpol.h>
#include "takt_proto.h"

/* at start: line running, fixture released; the robot at rest at pose 1 holding part 1, path clear, sensors live */
static takt_plc_status_t st = {.line_running = 1, .pose_id = 1, .gripper = 1, .payload_id = 1, .object_id = 1,
                               .object_pose_id = 1, .path_clear = 1};
static int verbose;
static uint64_t now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000u + (uint64_t)ts.tv_nsec / 1000000u;
}
/* live sensors report "now"; frozen ones keep the time they stopped */
static void sense(void) { if (!st.sensors_frozen) st.sensor_ts_ms = now_ms(); }

/* ---- lease ---- */
#define LEASE_POLL_MS 5u
#define LEASE_TOL_MS  20u   /* a stop counts as in time if made within this of the lease's end (polling + scheduling) */
static pthread_mutex_t lk = PTHREAD_MUTEX_INITIALIZER;   /* st: the dispatch thread and the lease thread */
static uint64_t last_renew_ms;
static void stop_line(void) {
    if (st.line_running) st.line_stops++;
    st.line_running = 0;
}
static void *lease_thread(void *arg) {
    (void)arg;
    uint64_t prev_poll = now_ms();
    for (;;) {
        struct timespec t = {0, (long)LEASE_POLL_MS * 1000000L};
        nanosleep(&t, NULL);
        pthread_mutex_lock(&lk);
        uint64_t now = now_ms();
        int unscheduled = now - prev_poll > (uint64_t)LEASE_POLL_MS + LEASE_TOL_MS;   /* this thread itself was held off */
        prev_poll = now;
        if (st.lease_ms && !st.lease_latched && now - last_renew_ms > st.lease_ms) {   /* takt-mgr went quiet */
            stop_line();
            st.lease_latched = 1;
            st.lease_lapses++;
            if (now - last_renew_ms <= (uint64_t)st.lease_ms + LEASE_TOL_MS) st.stops_in_time++;
            else { st.stops_late++; if (unscheduled) st.late_unscheduled++; }
            st.lease_ms = 0;
            if (verbose) fprintf(stderr, "plc-sim: lease lapsed: line stopped and latched\n");
        }
        if (st.lease_latched && st.line_running) {   /* oracle: nothing may run the line while latched */
            st.resumed_unacked++;
            stop_line();
        }
        pthread_mutex_unlock(&lk);
    }
    return NULL;
}
static resmgr_connect_funcs_t connect_funcs;
static resmgr_io_funcs_t io_funcs;
static iofunc_attr_t attr;
static int verbose, allow_any, sup_uid = -1, run_uid = -1;
static char readbuf[640];
static int readlen;

static int client_euid(resmgr_context_t *ctp, uid_t *euid) {
    struct _client_info *ci = NULL;
    if (iofunc_client_info_ext(ctp, 0, &ci, 0) != EOK || !ci) return -1;
    *euid = ci->cred.euid;
    iofunc_client_info_ext_free(&ci);
    return 0;
}

static int io_read(resmgr_context_t *ctp, io_read_t *msg, RESMGR_OCB_T *ocb) {
    int status = iofunc_read_verify(ctp, msg, ocb, NULL);
    if (status != EOK) return status;
    if ((msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE) return ENOSYS;
    pthread_mutex_lock(&lk);   /* (snapshot under the lock; released below once formatted) */
    if (ocb->offset == 0)
        readlen = snprintf(readbuf, sizeof readbuf,
                           "fixture=%s line=%s line_stops=%u clamps=%u n_segments=%u goal_mask=0x%x commits=%u "
                           "unsafe_commits=%u unsafe_releases=%u denied=%u pose=%u velocity_mm_s=%u gripper=%s payload=%u "
                           "object=%u object_pose=%u path=%s sensors=%s lease_ms=%u latched=%u lapses=%u takeovers=%u "
                           "stops_in_time=%u stops_late=%u acks=%u starts_refused=%u resumed_unacked=%u\n",
                           st.clamped ? "clamped" : "released", st.line_running ? "running" : "stopped",
                           st.line_stops, st.clamp_count, st.n_segments, st.goal_mask, st.commits,
                           st.unsafe_commits, st.unsafe_releases, st.denied, st.pose_id, st.velocity_mm_s,
                           st.gripper ? "closed" : "open", st.payload_id, st.object_id, st.object_pose_id,
                           st.path_clear ? "clear" : "blocked", st.sensors_frozen ? "frozen" : "live", st.lease_ms,
                           st.lease_latched, st.lease_lapses, st.lease_takeovers, st.stops_in_time, st.stops_late,
                           st.lease_acks, st.starts_refused, st.resumed_unacked);
    pthread_mutex_unlock(&lk);
    size_t nbytes = 0;
    if (ocb->offset < readlen) {
        nbytes = (size_t)(readlen - ocb->offset);
        if (nbytes > msg->i.nbytes) nbytes = msg->i.nbytes;
    }
    _IO_SET_READ_NBYTES(ctp, nbytes);
    if (nbytes == 0) return _RESMGR_NPARTS(0);
    SETIOV(ctp->iov, readbuf + ocb->offset, nbytes);
    ocb->offset += (off_t)nbytes;
    return _RESMGR_NPARTS(1);
}

static int all_goals_hold(void) {
    if (st.n_segments == 0 || st.n_segments > 32) return 0;
    uint32_t full = st.n_segments == 32 ? 0xffffffffu : ((1u << st.n_segments) - 1u);
    return (st.goal_mask & full) == full;
}

static int io_devctl_locked(resmgr_context_t *ctp, io_devctl_t *msg, RESMGR_OCB_T *ocb);
static int io_devctl(resmgr_context_t *ctp, io_devctl_t *msg, RESMGR_OCB_T *ocb) {
    pthread_mutex_lock(&lk);
    int rc = io_devctl_locked(ctp, msg, ocb);
    pthread_mutex_unlock(&lk);
    return rc;
}
static int io_devctl_locked(resmgr_context_t *ctp, io_devctl_t *msg, RESMGR_OCB_T *ocb) {
    int status = iofunc_devctl_default(ctp, msg, ocb);
    if (status != _RESMGR_DEFAULT) return status;
    void *data = _DEVCTL_DATA(msg->i);
    size_t in = msg->i.nbytes;
    const char *what = NULL;
    int dcmd = msg->i.dcmd;
    if (st.link_cut_pid && (uint32_t)ctp->info.pid == st.link_cut_pid && dcmd != TAKT_PLC_LINK) {
        st.link_dropped++;   /* the link from that process is cut: its message never arrives */
        return EIO;
    }

    if (dcmd != TAKT_PLC_GET) {   /* everything except GET changes the cell: privileged */
        uid_t euid;
        int known = client_euid(ctp, &euid) == 0;
        int is_root = known && euid == 0;
        /* -S uid: the supervisor runs as its own uid (so a root AI cannot signal it); it may actuate, not set WORLD */
        int is_sup = known && sup_uid >= 0 && euid == (uid_t)sup_uid;
        int needs_root_always = dcmd == TAKT_PLC_WORLD || dcmd == TAKT_PLC_LINK;
        int privileged = needs_root_always ? is_root : (is_root || is_sup);
        if (!privileged && (needs_root_always || !allow_any)) {
            st.denied++;
            if (verbose) fprintf(stderr, "plc-sim: dcmd 0x%x denied (not privileged)\n", dcmd);
            return EPERM;
        }
    }
    switch (dcmd) {
    case TAKT_PLC_CLAMP:
        if (st.lease_latched) { st.starts_refused++; return EBUSY; }
        st.clamped = 1; st.clamp_count++; what = "clamp"; break;
    case TAKT_PLC_UNCLAMP:
        if (st.clamped && !all_goals_hold()) st.unsafe_releases++;
        st.clamped = 0;
        what = "unclamp";
        break;
    case TAKT_PLC_LINE_STOP:
        stop_line();   /* counts transitions running -> stopped */
        st.lease_latched = 1;   /* a supervisor stop (HOLD_SAFE) is latched too: only the operator's ACK clears it, so a
                                 * supervisor that restarts while the cell is held finds it held (TAKEOVER) */
        what = "line-stop";
        break;
    case TAKT_PLC_LINE_START:
        if (st.lease_latched) { st.starts_refused++; return EBUSY; }   /* only an ACK clears a lapsed-lease stop */
        st.line_running = 1; what = "line-start"; break;
    case TAKT_PLC_LEASE: {
        if (in < sizeof(takt_plc_cmd_t)) return EINVAL;
        uint32_t ms = ((takt_plc_msg_t *)data)->cmd.lease_ms;
        if (st.lease_latched && ms) return EBUSY;   /* stopped and latched: no renewal; this supervisor must hold */
        st.lease_ms = ms;
        last_renew_ms = now_ms();
        break;
    }
    case TAKT_PLC_TAKEOVER:
        if (st.lease_ms || st.lease_latched) {   /* the previous supervisor left mid-job */
            if (st.lease_ms && !st.lease_latched) { st.lease_takeovers++; st.stops_in_time++; }   /* before its lease ran out */
            stop_line();
            st.lease_latched = 1;
            st.lease_ms = 0;
            what = "takeover";
        }
        break;
    case TAKT_PLC_ACK:
        if (st.lease_latched) { st.lease_latched = 0; st.lease_acks++; what = "ack"; }
        break;
    case TAKT_PLC_GET:        break;
    case TAKT_PLC_LINK:
        if (in < sizeof(takt_plc_cmd_t)) return EINVAL;
        st.link_cut_pid = ((takt_plc_msg_t *)data)->cmd.cut_pid;
        what = st.link_cut_pid ? "link-cut" : "link-restored";
        break;
    case TAKT_PLC_COMMIT: {
        if (in < sizeof(takt_plc_cmd_t)) return EINVAL;
        uint32_t seg = ((takt_plc_msg_t *)data)->cmd.segment;
        st.commits++;
        uint32_t need = seg >= 31 ? 0xffffffffu : ((1u << (seg + 1)) - 1u);   /* goals 0..seg must all hold */
        if (seg >= 32 || (st.goal_mask & need) != need) st.unsafe_commits++;
        what = "commit";
        break;
    }
    case TAKT_PLC_WORLD: {
        if (in < sizeof(takt_plc_cmd_t)) return EINVAL;
        takt_plc_cmd_t w = ((takt_plc_msg_t *)data)->cmd;
        if (w.n_segments > 32) return EINVAL;
        st.n_segments = w.n_segments;
        st.goal_mask = w.goal_mask;
        if (w.snap) {
            st.sensors_frozen = 0;
            sense();   /* the values below are fresh as of now ... */
            st.pose_id = w.pose_id; st.velocity_mm_s = w.velocity_mm_s; st.gripper = w.gripper;
            st.payload_id = w.payload_id; st.object_id = w.object_id; st.object_pose_id = w.object_pose_id;
            st.path_clear = w.path_clear;
            st.sensors_frozen = w.freeze ? 1u : 0u;   /* ... and, if frozen, stay at this timestamp */
        }
        break;
    }
    default: return ENOSYS;
    }
    sense();
    if (what && verbose)
        fprintf(stderr, "plc-sim: %s -> clamped=%u line_running=%u line_stops=%u\n", what, st.clamped,
                st.line_running, st.line_stops);
    memset(&msg->o, 0, sizeof msg->o);
    memcpy(data, &st, sizeof st);
    msg->o.nbytes = sizeof st;
    return _RESMGR_PTR(ctp, &msg->o, sizeof msg->o + sizeof st);
}

int main(int argc, char **argv) {
    int opt, keep = 0;
    const char *path = TAKT_PLC_PATH;
    while ((opt = getopt(argc, argv, "vkAd:S:U:")) != -1) {
        if (opt == 'v') verbose = 1;
        else if (opt == 'k') keep = 1;
        else if (opt == 'A') allow_any = 1;
        else if (opt == 'd') path = optarg;
        else if (opt == 'S') sup_uid = atoi(optarg);
        else if (opt == 'U') run_uid = atoi(optarg);
        else { fprintf(stderr, "usage: %s [-v] [-k] [-A] [-d path] [-S supervisor_uid] [-U run_uid]\n", argv[0]); return 1; }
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
    rattr.msg_max_size = 1024;
    if (secpol_resmgr_attach(NULL, dpp, &rattr, path, _FTYPE_ANY, 0, &connect_funcs, &io_funcs, &attr, NULL) == -1) {
        perror("resmgr_attach");
        return 1;
    }
    dispatch_context_t *ctp = dispatch_context_alloc(dpp);
    if (!ctp) { perror("dispatch_context_alloc"); return 1; }
    {   /* the lease checker: its own thread, above the supervisor's watchdog pulse (21) */
        pthread_attr_t a;
        struct sched_param sp = {.sched_priority = 25};
        pthread_attr_init(&a);
        pthread_attr_setinheritsched(&a, PTHREAD_EXPLICIT_SCHED);
        pthread_attr_setschedpolicy(&a, SCHED_RR);
        pthread_attr_setschedparam(&a, &sp);
        pthread_t lt;
        if (pthread_create(&lt, &a, lease_thread, NULL) != 0) { perror("plc-sim: lease thread"); return 1; }
    }
    /* with a security policy: switch to the policy's derived "run" type and leave abilities to the kernel;
     * without one: deny and lock every procmgr ability ourselves */
    if (!keep) {
        int policy = secpol_transition_type(NULL, NULL, 0) == 0;
        /* -U: leave uid 0 once set up, so a root client cannot signal or ptrace us */
        if (run_uid >= 0 && (setgid((gid_t)run_uid) != 0 || setuid((uid_t)run_uid) != 0)) { perror("plc-sim: -U"); return 1; }
        if (!policy && procmgr_ability(0, PROCMGR_ADN_ROOT | PROCMGR_ADN_NONROOT | PROCMGR_AOP_DENY | PROCMGR_AOP_LOCK |
                                               PROCMGR_AID_EOL) != EOK)
            perror("procmgr_ability");
    }
    if (verbose) fprintf(stderr, "plc-sim: %s ready%s\n", path, allow_any ? " (ANY user may actuate)" : "");
    for (;;) {
        if (dispatch_block(ctp) == NULL) {
            if (errno == EINTR) continue;
            perror("dispatch_block");
            return 1;
        }
        dispatch_handler(ctp);
    }
}
