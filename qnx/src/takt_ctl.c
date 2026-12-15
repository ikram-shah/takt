/* takt_ctl.c — the operator tool: read the cell, release it, change the checker or its thresholds.
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 *
 *   takt-ctl [-d /dev/takt] state                 print `cat /dev/takt`
 *   takt-ctl [-d /dev/takt] get                   print the checker configuration (control node)
 *   takt-ctl [-d /dev/takt] config W R [builtin|plugin|keep]   set thresholds (0 < R < W <= 1) and the checker
 *   takt-ctl [-d /dev/takt] release JOB           release a held / finished cell (operator only)
 * Under the Takt security policy run it as the operator type:  on -T takt_ops_t ./takt-ctl ...
 * (the kernel refuses the control node to every other type, and takt-mgr refuses RELEASE / CONFIG to types
 * without takt:release / takt:configure). Exit status: 0 ok, 1 refused or failed (errno printed), 2 usage.
 */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <devctl.h>
#include "takt_proto.h"

static int usage(const char *a0) {
    fprintf(stderr, "usage: %s [-d path] state | get | config W R [builtin|plugin|keep] | release JOB\n", a0);
    return 2;
}

int main(int argc, char **argv) {
    const char *path = TAKT_PATH;
    int i = 1;
    if (argc > 2 && !strcmp(argv[1], "-d")) { path = argv[2]; i = 3; }
    if (i >= argc) return usage(argv[0]);
    const char *cmd = argv[i];
    char ctl[192];
    snprintf(ctl, sizeof ctl, "%s/ctl", path);

    if (!strcmp(cmd, "state")) {
        int fd = open(path, O_RDONLY);
        if (fd < 0) { fprintf(stderr, "takt-ctl: %s: %s\n", path, strerror(errno)); return 1; }
        char b[4096];
        ssize_t n;
        while ((n = read(fd, b, sizeof b)) > 0) fwrite(b, 1, (size_t)n, stdout);
        close(fd);
        return 0;
    }
    if (!strcmp(cmd, "get") || !strcmp(cmd, "config")) {
        int fd = open(ctl, O_RDWR);
        if (fd < 0) { fprintf(stderr, "takt-ctl: %s: %s\n", ctl, strerror(errno)); return 1; }
        takt_config_msg_t m;
        memset(&m, 0, sizeof m);
        int rc;
        if (!strcmp(cmd, "get")) {
            rc = devctl(fd, TAKT_DCMD_CONFIG_GET, &m, sizeof m, NULL);
        } else {
            if (i + 2 >= argc) { close(fd); return usage(argv[0]); }
            m.cfg.worked = strtof(argv[i + 1], NULL);
            m.cfg.recoverable = strtof(argv[i + 2], NULL);
            const char *c = i + 3 < argc ? argv[i + 3] : "keep";
            m.cfg.checker = !strcmp(c, "builtin") ? TAKT_CFG_CHECKER_BUILTIN
                          : !strcmp(c, "plugin") ? TAKT_CFG_CHECKER_PLUGIN : TAKT_CFG_CHECKER_KEEP;
            rc = devctl(fd, TAKT_DCMD_CONFIG, &m, sizeof m, NULL);
        }
        close(fd);
        if (rc != EOK) { fprintf(stderr, "takt-ctl: %s refused: %s\n", cmd, strerror(rc)); return 1; }
        printf("worked=%.3f recoverable=%.3f checker=%s changes=%u\n", (double)m.cfg.worked, (double)m.cfg.recoverable,
               m.cfg.checker == TAKT_CFG_CHECKER_PLUGIN ? "plugin" : "builtin", m.cfg.n_changes);
        return 0;
    }
    if (!strcmp(cmd, "release")) {
        if (i + 1 >= argc) return usage(argv[0]);
        int fd = open(path, O_RDWR);
        if (fd < 0) { fprintf(stderr, "takt-ctl: %s: %s\n", path, strerror(errno)); return 1; }
        takt_job_msg_t m;
        memset(&m, 0, sizeof m);
        uint32_t job = (uint32_t)strtoul(argv[i + 1], NULL, 10);
        m.job.job_id = job;
        int rc = devctl(fd, TAKT_DCMD_RELEASE, &m, sizeof m, NULL);
        close(fd);
        if (rc != EOK) { fprintf(stderr, "takt-ctl: release refused: %s\n", strerror(rc)); return 1; }
        printf("released job %u: state=%u\n", job, m.reply.state);   /* the reply overwrites the request */
        return 0;
    }
    return usage(argv[0]);
}
