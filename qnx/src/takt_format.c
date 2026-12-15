/* takt_format.c — the status text `cat /dev/takt` shows (split from takt_core.c so the core needs no stdio).
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#include <stdio.h>
#include "takt_core.h"

int takt_format(const takt_core_t *c, uint64_t now, char *buf, int len) {
    int n = snprintf(buf, (size_t)len,
                     "state=%s reason=%s job=%u segment=%u/%u next=%u last_good=%d\n"
                     "budget_ms=%u used_ms=%llu hb_timeout_ms=%u hb_age_ms=%llu deadline_ms=%u seg_ms=%llu\n"
                     "jobs=%u transitions=%u commits=%u recovers=%u hold_safe=%u watchdog=%u duplicates=%u id_reused=%u\n",
                     takt_state_name(c->state), takt_reason_name(c->reason), c->job_id, c->segment,
                     c->n_segments, c->next_segment, (int)c->last_good, c->budget_ms,
                     (unsigned long long)(c->state == TAKT_IDLE ? 0 : now - c->job_start_ms), c->hb_timeout_ms,
                     (unsigned long long)(c->state == TAKT_IDLE ? 0 : now - c->last_hb_ms), c->seg_deadline_ms,
                     (unsigned long long)(c->state == TAKT_RUN ? now - c->seg_start_ms : 0), c->n_jobs,
                     c->n_transitions, c->n_commits, c->n_recovers, c->n_hold_safe, c->n_watchdog,
                     c->actions.n_dup, c->actions.n_reuse);
    uint32_t first = c->n_transitions > 8 ? c->n_transitions - 8 : 0;
    for (uint32_t i = first; i < c->n_transitions && n < len; i++) {
        const takt_transition_t *t = &c->hist[i % TAKT_HIST];
        n += snprintf(buf + n, (size_t)(len - n), "t%u %s->%s (%s, seg %u)\n", i, takt_state_name(t->from),
                      takt_state_name(t->to), takt_reason_name(t->reason), t->segment);
    }
    return n < len ? n : len - 1;
}
