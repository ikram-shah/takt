/* takt_trace.h — append-only, hash-chained per-step trace of supervisor decisions (the eval record).
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 *
 * One JSON object per line, fixed key order, no timestamps:
 *   {"seq":12,"cell":"/dev/takt0","job":5,"step":3,"seg":1,"event":"check","verdict":"RECOVERABLE",
 *    "score_milli":500,"action":"rollback","to":0,"reason":"recoverable","state":"RECOVER","outcome":"",
 *    "prev":"<64 hex>","hash":"<64 hex>"}
 * hash = SHA-256 of the line up to (not including) ,"hash": — and that text contains "prev", the previous
 * record's hash, so editing, deleting or reordering any record breaks the chain from that point on.
 * The first record of a file chains from 64 zeros.
 */
#ifndef TAKT_TRACE_H
#define TAKT_TRACE_H

#include <stddef.h>
#include <stdint.h>

#define TAKT_TRACE_LINE_MAX 640

typedef struct {
    uint32_t job, step, seg;
    const char *event;    /* begin | check | result | watchdog | budget | interlock | release | outcome */
    const char *verdict;  /* WORKED | RECOVERABLE | FAILED | "" */
    int score_milli;      /* -1 if no checker score */
    const char *action;   /* run | commit | done | rollback | hold_safe | release | "" */
    int to;               /* rollback / next segment, -1 if none */
    const char *reason;   /* takt_reason_name() */
    const char *state;    /* state after the step */
    const char *outcome;  /* "" except on event "outcome": done | hold_safe | aborted */
} takt_trace_rec_t;

typedef struct {
    char prev[65];        /* hex hash of the last record written */
    uint64_t seq;         /* seq of the next record */
    int fd;
    char cell[64];
    char last[TAKT_TRACE_LINE_MAX];   /* the line the last successful append wrote (for an in-memory copy) */
    int last_len;
} takt_trace_t;

/* SHA-256 (FIPS 180-4) and the link rule: takt_chain.h */
#include "takt_chain.h"

/* format one record (pure); returns length incl. trailing '\n', or -1. Updates nothing. */
int takt_trace_format(char *buf, size_t n, const char *cell, uint64_t seq, const char *prev_hex,
                      const takt_trace_rec_t *r, char hash_hex_out[65]);

/* open for append (O_APPEND|O_CREAT, mode 0644) and resume the chain from the file's last record */
int takt_trace_open(takt_trace_t *t, const char *path, const char *cell);
/* format the next record into t->last and advance the chain WITHOUT writing (the caller writes t->last later) */
int takt_trace_next(takt_trace_t *t, const takt_trace_rec_t *r);
/* append one record with a single write(); returns 0 or errno */
int takt_trace_append(takt_trace_t *t, const takt_trace_rec_t *r);

/* verify one line against the expected previous hash; on success copies its hash to prev_hex and returns 0.
 * Returns 1 bad format, 2 prev mismatch (chain broken), 3 hash mismatch (record edited). */
int takt_trace_verify_line(const char *line, char prev_hex[65]);

/* small field readers for verifiers (return 0 if found) */
int takt_trace_get_u(const char *line, const char *key, unsigned long long *v);
int takt_trace_get_s(const char *line, const char *key, char *out, size_t n);

#endif
