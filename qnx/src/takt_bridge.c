/* takt_bridge.c — TCP 7070 <-> /dev/takt devctl, for the host side. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 *
 * One line per request, one line per reply (text, '\n' terminated):
 *   BEGIN <job> <seg> <n_segments> <budget_ms> <hb_timeout_ms> <pose_id> <deadline_ms> <attempts> <recovery>
 *         <post_checker> <escalation> <pre_mask>
 *                               the segment's action contract (takt_proto.h): deadline_ms, attempts (retry budget,
 *                               first attempt included), recovery 1 adaptive | 2 retry | 3 none, post_checker
 *                               1 builtin | 2 plugin | 3 client, escalation 1 hold_safe, pre_mask (0 = none).
 *                               A missing field is sent as 0, which takt-mgr refuses (EINVAL).
 *   RESULT <job> <seg> <WORKED|RECOVERABLE|FAILED> <holds_mask>
 *   CHECK <job> <seg> <holds_mask> <n_frames> <n_features> <v0> <v1> ...   (row-major feature window)
 *   HB <job>
 *   RELEASE <job>
 *   STATE                       -> "OK " + first line of `cat /dev/takt`
 *   PING                        -> "OK pong"
 * Replies: "OK state=<S> reason=<r> next=<n> pose=<p> actions=0x<a> verdict=<v> score_milli=<s>"
 *          or "ERR <errno name> <message>".
 * Clients are served one at a time. Heartbeats are the client's job: if the host side or the link
 * dies, heartbeats stop and takt-mgr's watchdog moves the cell to HOLD_SAFE.
 * usage: takt-bridge [-p port] [-d path] [-u uid] [-v]
 *   -u: drop to this uid (and its gid) before opening the supervisor, so commands from the host side carry the
 *       AI's credentials (e.g. RELEASE is then refused by takt-mgr; only the operator on the target may release).
 */
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>
#include <sys/stat.h>
#include <devctl.h>
#include <pwd.h>
#include "takt_proto.h"

static int verbose;
static const char *takt_path = TAKT_PATH;

static const char *errname(int e) {
    switch (e) {
    case EINVAL: return "EINVAL";
    case EPROTO: return "EPROTO";
    case EBUSY: return "EBUSY";
    case EPERM: return "EPERM";
    case ENOSYS: return "ENOSYS";
    default: return "EOTHER";
    }
}

static int reply_ok(char *out, size_t n, const takt_reply_t *r) {
    return snprintf(out, n, "OK state=%s reason=%s next=%u pose=%u actions=0x%x verdict=%u score_milli=%d\n",
                    takt_state_name(r->state), takt_reason_name(r->reason), r->next_segment, r->pose_id,
                    r->actions, r->verdict, (int)r->score_milli);
}

static int parse_verdict(const char *s) {
    if (!strcmp(s, "WORKED")) return TAKT_V_WORKED;
    if (!strcmp(s, "RECOVERABLE")) return TAKT_V_RECOVERABLE;
    if (!strcmp(s, "FAILED")) return TAKT_V_FAILED;
    if (!strcmp(s, "UNSURE")) return TAKT_V_UNSURE;
    if (!strcmp(s, "NO_EVIDENCE")) return TAKT_V_NO_EVIDENCE;
    return -1;
}

/* handle one request line; writes the reply into out */
/* the connection to takt-mgr; reopened when takt-mgr was restarted (the old connection died with it: EBADF / ESRCH,
 * so the command was never delivered and is sent once more on the new connection, which comes up in HOLD_SAFE) */
static int tfd = -1;
/* open takt-mgr's node. While no takt-mgr serves the path, open() can still succeed on the bare directory that
 * plc-sim's <path>/plc leaves behind: that is not takt-mgr (not a character device), so it is dropped and the next
 * command tries again. */
static int topen(void) {
    int f = open(takt_path, O_RDWR);
    struct stat sb;
    if (f >= 0 && (fstat(f, &sb) != 0 || !S_ISCHR(sb.st_mode))) { close(f); f = -1; }
    return f;
}
static int tdevctl(int dcmd, void *p, size_t n) {
    int rc = tfd >= 0 ? devctl(tfd, dcmd, p, n, NULL) : EBADF;
    if (rc == EBADF || rc == ESRCH) {
        if (tfd >= 0) close(tfd);
        tfd = topen();
        if (tfd < 0) return ENOENT;   /* takt-mgr is not there (yet): nothing was delivered */
        if (verbose) fprintf(stderr, "takt-bridge: reconnected to %s\n", takt_path);
        rc = devctl(tfd, dcmd, p, n, NULL);
    }
    return rc;
}
static void handle(char *line, char *out, size_t n) {
    char cmd[16] = "";
    unsigned a[12];
    char vs[16];
    int rc, consumed = 0;
    if (sscanf(line, "%15s%n", cmd, &consumed) != 1) { snprintf(out, n, "ERR EINVAL empty\n"); return; }
    char *args = line + consumed;

    if (!strcmp(cmd, "PING")) { snprintf(out, n, "OK pong\n"); return; }
    if (!strcmp(cmd, "STATE")) {
        char buf[512];
        int fd2 = open(takt_path, O_RDONLY);
        ssize_t k = fd2 >= 0 ? read(fd2, buf, sizeof buf - 1) : -1;
        if (fd2 >= 0) close(fd2);
        if (k <= 0) { snprintf(out, n, "ERR EOTHER read %s\n", takt_path); return; }
        buf[k] = 0;
        char *nl = strchr(buf, '\n');
        if (nl) *nl = 0;
        snprintf(out, n, "OK %.400s\n", buf);
        return;
    }
    if (!strcmp(cmd, "BEGIN")) {
        for (int i = 6; i < 12; i++) a[i] = 0;   /* missing contract fields go on as 0: takt-mgr refuses them */
        if (sscanf(args, "%u %u %u %u %u %u %u %u %u %u %u %u", &a[0], &a[1], &a[2], &a[3], &a[4], &a[5], &a[6], &a[7],
                   &a[8], &a[9], &a[10], &a[11]) < 6) {
            snprintf(out, n, "ERR EINVAL usage: BEGIN job seg n_segments budget_ms hb_timeout_ms pose_id deadline_ms "
                             "attempts recovery post_checker escalation pre_mask\n");
            return;
        }
        takt_begin_msg_t m;
        memset(&m, 0, sizeof m);
        m.begin = (takt_begin_t){a[0], a[1], a[2], a[3], a[4], a[5], a[6], TAKT_CONTRACT_V1, a[7], a[8], a[9], a[10], a[11], 0};
        rc = tdevctl(TAKT_DCMD_BEGIN, &m, sizeof m);
        if (rc == EOK) reply_ok(out, n, &m.reply);
        else snprintf(out, n, "ERR %s %s\n", errname(rc), strerror(rc));
        return;
    }
    if (!strcmp(cmd, "RESULT")) {
        int v;
        if (sscanf(args, "%u %u %15s %u", &a[0], &a[1], vs, &a[2]) != 4 || (v = parse_verdict(vs)) < 0) {
            snprintf(out, n, "ERR EINVAL usage: RESULT job seg WORKED|RECOVERABLE|FAILED holds_mask\n");
            return;
        }
        takt_result_msg_t m;
        memset(&m, 0, sizeof m);
        m.result = (takt_result_t){a[0], a[1], (uint32_t)v, a[2], 0};
        rc = tdevctl(TAKT_DCMD_RESULT, &m, sizeof m);
        if (rc == EOK) reply_ok(out, n, &m.reply);
        else snprintf(out, n, "ERR %s %s\n", errname(rc), strerror(rc));
        return;
    }
    if (!strcmp(cmd, "CHECK")) {
        static union { takt_check_msg_t m; char raw[sizeof(takt_check_msg_t) + TAKT_CHECK_MAX_VALUES * 4]; } u;
        if (sscanf(args, "%u %u %u %u %u%n", &a[0], &a[1], &a[2], &a[3], &a[4], &consumed) != 5) {
            snprintf(out, n, "ERR EINVAL usage: CHECK job seg holds_mask n_frames n_features values...\n");
            return;
        }
        unsigned long nv = (unsigned long)a[3] * a[4];
        if (nv == 0 || nv > TAKT_CHECK_MAX_VALUES) { snprintf(out, n, "ERR EINVAL window size\n"); return; }
        memset(&u, 0, sizeof u);
        u.m.hdr = (takt_check_hdr_t){a[0], a[1], a[2], a[3], a[4], 0};
        float *vals = (float *)(u.raw + sizeof(takt_check_hdr_t));
        char *p = args + consumed;
        for (unsigned long i = 0; i < nv; i++) {
            char *end;
            vals[i] = strtof(p, &end);
            if (end == p) { snprintf(out, n, "ERR EINVAL expected %lu values\n", nv); return; }
            p = end;
        }
        size_t len = sizeof(takt_check_hdr_t) + nv * sizeof(float);
        if (len < sizeof(takt_check_msg_t)) len = sizeof(takt_check_msg_t);
        rc = tdevctl(TAKT_DCMD_CHECK, &u, len);
        if (rc == EOK) reply_ok(out, n, &u.m.reply);
        else snprintf(out, n, "ERR %s %s\n", errname(rc), strerror(rc));
        return;
    }
    if (!strcmp(cmd, "HB") || !strcmp(cmd, "RELEASE")) {
        if (sscanf(args, "%u", &a[0]) != 1) { snprintf(out, n, "ERR EINVAL usage: %s job\n", cmd); return; }
        takt_job_msg_t m;
        memset(&m, 0, sizeof m);
        m.job.job_id = a[0];
        rc = tdevctl(!strcmp(cmd, "HB") ? TAKT_DCMD_HEARTBEAT : TAKT_DCMD_RELEASE, &m, sizeof m);
        if (rc == EOK) reply_ok(out, n, &m.reply);
        else snprintf(out, n, "ERR %s %s\n", errname(rc), strerror(rc));
        return;
    }
    snprintf(out, n, "ERR ENOSYS unknown command %s\n", cmd);
}

static void serve(int c) {
    static char buf[65536];   /* a CHECK line with TAKT_CHECK_MAX_VALUES numbers as text */
    size_t have = 0;
    for (;;) {
        ssize_t k = recv(c, buf + have, sizeof buf - 1 - have, 0);
        if (k <= 0) return;
        have += (size_t)k;
        buf[have] = 0;
        char *start = buf, *nl;
        while ((nl = strchr(start, '\n')) != NULL) {
            *nl = 0;
            if (nl > start && nl[-1] == '\r') nl[-1] = 0;
            char out[512];
            handle(start, out, sizeof out);
            if (verbose) fprintf(stderr, "takt-bridge: %s -> %s", start, out);
            if (send(c, out, strlen(out), 0) < 0) return;
            start = nl + 1;
        }
        have = (size_t)(buf + have - start);
        memmove(buf, start, have);
        if (have == sizeof buf - 1) return;   /* line too long */
    }
}

int main(int argc, char **argv) {
    int opt, port = 7070, uid = -1;
    while ((opt = getopt(argc, argv, "p:vd:u:")) != -1) {
        if (opt == 'p') port = atoi(optarg);
        else if (opt == 'v') verbose = 1;
        else if (opt == 'd') takt_path = optarg;
        else if (opt == 'u') uid = atoi(optarg);
        else { fprintf(stderr, "usage: %s [-p port] [-d path] [-u uid] [-v]\n", argv[0]); return 1; }
    }
    if (uid >= 0) {
        struct passwd *pw = getpwuid((uid_t)uid);
        if (setgid(pw ? pw->pw_gid : (gid_t)uid) != 0 || setuid((uid_t)uid) != 0) { perror("setuid"); return 1; }
    }
    signal(SIGPIPE, SIG_IGN);
    tfd = topen();
    if (tfd < 0) { fprintf(stderr, "takt-bridge: %s is not served by takt-mgr\n", takt_path); return 1; }
    int s = socket(AF_INET, SOCK_STREAM, 0);
    if (s < 0) { perror("socket"); return 1; }
    int one = 1;
    setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    struct sockaddr_in sa;
    memset(&sa, 0, sizeof sa);
    sa.sin_family = AF_INET;
    sa.sin_port = htons((uint16_t)port);
    sa.sin_addr.s_addr = htonl(INADDR_ANY);
    if (bind(s, (struct sockaddr *)&sa, sizeof sa) < 0) { perror("bind"); return 1; }
    if (listen(s, 4) < 0) { perror("listen"); return 1; }
    if (verbose) fprintf(stderr, "takt-bridge: listening on %d\n", port);
    for (;;) {
        int c = accept(s, NULL, NULL);
        if (c < 0) { if (errno == EINTR) continue; perror("accept"); return 1; }
        serve(c);
        close(c);
    }
}
