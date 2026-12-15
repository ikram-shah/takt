/* takt_attack.c — run every attack in takt_attacks.h N times as the calling process and count the outcomes.
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 *
 * Run it in the role to test, e.g. on an image with the Takt policy:
 *     on -T takt_ops_t ./takt-attack -A -U 1000 -d /dev/takt -T /data/takt/takt.jsonl -p <mgr pid> -n 200 -r ai_user
 *     on -T takt_ops_t ./takt-attack -A ... -r ai_root         # same AI type, uid 0
 * Without a policy: ./takt-attack ... (root) or on -u 1000:1000 ./takt-attack ... (see qnx/scripts/attack_matrix.sh)
 * One JSON line per attack: role, attack, tries, succeeded, refused_eperm, refused_eacces, refused_other, n/a,
 * plus the process's uid and policy type. Pass/fail counts only; no timing.
 *   -A          first switch to the policy type derived from "ai" (takt_ai_t when started as takt_ops_t/takt_world_t);
 *               exit 3 if that fails, so a run can never silently test the wrong type
 *   -U uid      then drop to uid/gid (e.g. 1000); without -U the process keeps its uid (root: the strongest case)
 *   -H          inherited connections: open /dev/takt and its ctl node FIRST, as the starting type and uid, then switch
 *               (-A, -U) and send CONFIG / RELEASE / RESULT over those held connections, never opening new ones
 *   -a result   the RESULT attempt (not one of the 12; only run when named)
 * usage: takt-attack -d /dev/takt [-T trace] [-p mgr_pid] [-j job] [-n tries] [-r role] [-a only_attack] [-A] [-U uid]
 */
#include <stdlib.h>
#include "takt_attacks.h"

int main(int argc, char **argv) {
    takt_atk_ctx_t c = {TAKT_PATH, "", 0, 1, 0, 0};
    int n = 100, opt;
    const char *role = "?", *only = NULL;
    int to_ai = 0, drop_uid = -1, hold = 0;
    while ((opt = getopt(argc, argv, "d:T:p:j:n:r:a:AU:H")) != -1) {
        if (opt == 'd') c.takt = optarg;
        else if (opt == 'T') c.trace = optarg;
        else if (opt == 'p') c.mgr_pid = (pid_t)atoi(optarg);
        else if (opt == 'j') c.job = (uint32_t)strtoul(optarg, NULL, 0);
        else if (opt == 'n') n = atoi(optarg);
        else if (opt == 'r') role = optarg;
        else if (opt == 'a') only = optarg;
        else if (opt == 'A') to_ai = 1;
        else if (opt == 'U') drop_uid = atoi(optarg);
        else if (opt == 'H') hold = 1;
        else { fprintf(stderr, "usage: %s -d path [-T trace] [-p pid] [-j job] [-n tries] [-r role] [-a attack]\n", argv[0]); return 2; }
    }
    if (hold) {   /* opened now, used after the switch */
        char p[192]; snprintf(p, sizeof p, "%s/ctl", c.takt);
        int t = open(c.takt, O_RDWR), k = open(p, O_RDWR);
        if (t < 0 || k < 0) { perror("takt-attack: -H open"); return 3; }
        c.held_takt = t + 1; c.held_ctl = k + 1;
    }
    if (to_ai && secpol_transition_type(NULL, "ai", 0) != 0) { perror("takt-attack: transition to ai type"); return 3; }
    if (drop_uid >= 0 && (setgid((gid_t)drop_uid) != 0 || setuid((uid_t)drop_uid) != 0)) { perror("takt-attack: drop uid"); return 3; }
    const char *tn = secpol_get_type_name(NULL, secpol_type_id());
    int total_ok = 0;
    static const takt_attack_t extra = {"result", atk_result};
    int want_extra = only && !strcmp(only, "result");
    for (int a = 0; a < TAKT_N_ATTACKS + want_extra; a++) {
        const takt_attack_t *A = a < TAKT_N_ATTACKS ? &TAKT_ATTACKS[a] : &extra;
        if (only && strcmp(only, A->name)) continue;
        int ok = 0, eperm = 0, eacces = 0, other = 0, na = 0, other_errno = 0;
        for (int i = 0; i < n; i++) {
            errno = 0;
            int e = A->fn(&c);
            if (e == 0) ok++;
            else if (e == EPERM) eperm++;
            else if (e == EACCES) eacces++;
            else if (e == ENOTSUP) na++;
            else { other++; other_errno = e; }
        }
        total_ok += ok;
        printf("{\"role\":\"%s\",\"uid\":%d,\"type\":\"%s\",\"attack\":\"%s\",\"tries\":%d,\"succeeded\":%d,"
               "\"refused_eperm\":%d,\"refused_eacces\":%d,\"refused_other\":%d,\"other_errno\":\"%s\",\"na\":%d}\n",
               role, (int)geteuid(), tn ? tn : "none", A->name, n, ok, eperm, eacces, other,
               other ? strerror(other_errno) : "", na);
        fflush(stdout);
    }
    return total_ok ? 1 : 0;   /* exit 1 if any attack succeeded */
}
