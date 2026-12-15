/* takt_trace_verify.c — verify a takt trace file and summarise it as an eval set.
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 *
 * usage: takt-trace-verify <trace.jsonl> [-c /dev/takt]
 *   checks every record's hash and the chain from 64 zeros; with -c also checks that the file ends exactly at
 *   the head hash takt-mgr publishes in `cat /dev/takt` (detects a truncated / suppressed tail).
 * prints: records, jobs, outcomes (done / hold_safe / aborted), steps by action; exit 0 if intact.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "takt_trace.h"

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: %s trace.jsonl [-c /dev/takt]\n", argv[0]); return 2; }
    const char *cell = (argc >= 4 && !strcmp(argv[2], "-c")) ? argv[3] : NULL;
    FILE *f = fopen(argv[1], "r");
    if (!f) { perror(argv[1]); return 2; }
    char prev[65], line[TAKT_TRACE_LINE_MAX];
    memset(prev, '0', 64); prev[64] = 0;
    unsigned long long n = 0, bad_at = 0, jobs = 0, done = 0, hold = 0, aborted = 0;
    unsigned long long a_run = 0, a_commit = 0, a_rollback = 0, a_hold = 0, a_done = 0, a_release = 0, n_config = 0;
    int bad = 0;
    while (fgets(line, sizeof line, f)) {
        int rc = takt_trace_verify_line(line, prev);
        if (rc != 0) { bad = rc; bad_at = n; break; }
        char ev[32] = "", ac[32] = "", out[32] = "";
        takt_trace_get_s(line, "event", ev, sizeof ev);
        takt_trace_get_s(line, "action", ac, sizeof ac);
        takt_trace_get_s(line, "outcome", out, sizeof out);
        unsigned long long step = 1;
        takt_trace_get_u(line, "step", &step);
        if (!strcmp(ev, "begin") && step == 0) jobs++;
        if (!strcmp(ev, "outcome")) { done += !strcmp(out, "done"); hold += !strcmp(out, "hold_safe"); aborted += !strcmp(out, "aborted"); }
        a_run += !strcmp(ac, "run"); a_commit += !strcmp(ac, "commit"); a_rollback += !strcmp(ac, "rollback");
        a_hold += !strcmp(ac, "hold_safe"); a_done += !strcmp(ac, "done"); a_release += !strcmp(ac, "release");
        n_config += !strcmp(ev, "config");   /* operator changed the checker / thresholds (part of no job) */
        n++;
    }
    fclose(f);
    int head_ok = -1;
    if (cell && !bad) {
        FILE *c = fopen(cell, "r");
        char buf[2048] = "";
        if (c) { size_t k = fread(buf, 1, sizeof buf - 1, c); buf[k] = 0; fclose(c); }
        char *h = strstr(buf, " head=");
        head_ok = h && !strncmp(h + 6, prev, 64);
    }
    printf("records=%llu chain=%s", n, bad ? "BROKEN" : "ok");
    if (bad) printf(" at_record=%llu (%s)", bad_at, bad == 1 ? "bad format" : bad == 2 ? "prev mismatch: record missing or reordered" : "hash mismatch: record edited");
    if (head_ok >= 0) printf(" head=%s", head_ok ? "matches takt-mgr" : "DIFFERS from takt-mgr (tail missing or extra)");
    printf("\njobs=%llu outcome_done=%llu outcome_hold_safe=%llu outcome_aborted=%llu\n", jobs, done, hold, aborted);
    printf("steps: run=%llu commit=%llu rollback=%llu hold_safe=%llu done=%llu release=%llu config=%llu\n", a_run, a_commit, a_rollback,
           a_hold, a_done, a_release, n_config);
    return (bad || head_ok == 0) ? 1 : 0;
}
