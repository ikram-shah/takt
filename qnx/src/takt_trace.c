/* takt_trace.c — see takt_trace.h. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include "takt_trace.h"
#include "takt_chain.h"

/* ---------------- records ---------------- */
static const char ZERO[65] = "0000000000000000000000000000000000000000000000000000000000000000";

int takt_trace_format(char *buf, size_t n, const char *cell, uint64_t seq, const char *prev_hex,
                      const takt_trace_rec_t *r, char hash_hex_out[65]) {
    int k = snprintf(buf, n,
                     "{\"seq\":%llu,\"cell\":\"%s\",\"job\":%u,\"step\":%u,\"seg\":%u,\"event\":\"%s\",\"verdict\":\"%s\","
                     "\"score_milli\":%d,\"action\":\"%s\",\"to\":%d,\"reason\":\"%s\",\"state\":\"%s\",\"outcome\":\"%s\","
                     "\"prev\":\"%s\"",
                     (unsigned long long)seq, cell, r->job, r->step, r->seg, r->event, r->verdict ? r->verdict : "",
                     r->score_milli, r->action ? r->action : "", r->to, r->reason ? r->reason : "",
                     r->state ? r->state : "", r->outcome ? r->outcome : "", prev_hex);
    if (k < 0 || (size_t)k + 80 >= n) return -1;
    char hex[65];
    takt_sha256_hex(buf, (size_t)k, hex);
    k += snprintf(buf + k, n - (size_t)k, ",\"hash\":\"%s\"}\n", hex);
    if (hash_hex_out) memcpy(hash_hex_out, hex, 65);
    return k;
}

int takt_trace_get_s(const char *line, const char *key, char *out, size_t n) {
    char pat[40];
    snprintf(pat, sizeof pat, "\"%s\":\"", key);
    const char *p = strstr(line, pat);
    if (!p) return -1;
    p += strlen(pat);
    const char *e = strchr(p, '"');
    if (!e || (size_t)(e - p) >= n) return -1;
    memcpy(out, p, (size_t)(e - p));
    out[e - p] = 0;
    return 0;
}

int takt_trace_get_u(const char *line, const char *key, unsigned long long *v) {
    char pat[40];
    snprintf(pat, sizeof pat, "\"%s\":", key);
    const char *p = strstr(line, pat);
    if (!p) return -1;
    char *end;
    *v = strtoull(p + strlen(pat), &end, 10);
    return end == p + strlen(pat) ? -1 : 0;
}

int takt_trace_verify_line(const char *line, char prev_hex[65]) {
    const char *h = strstr(line, ",\"hash\":\"");
    if (!h || strlen(h) < 9 + 64 + 2) return 1;
    /* the hash must be the last field and nothing may follow it: an appended field after the hash would not be
     * covered by it (and a JSON parser keeps the LAST of two duplicate keys) */
    for (int i = 0; i < 64; i++) { char c = h[9 + i]; if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) return 1; }
    if (strcmp(h + 9 + 64, "\"}\n") != 0 && strcmp(h + 9 + 64, "\"}") != 0) return 1;
    char prev[65], hex[65];
    if (takt_trace_get_s(line, "prev", prev, sizeof prev) != 0 || strlen(prev) != 64) return 1;
    uint8_t pb[32], out[32];   /* the same link rule the browser runs (takt_chain.c) */
    for (int i = 0; i < 32; i++) {
        unsigned v = 0;
        for (int j = 0; j < 2; j++) {
            char c = prev_hex[2 * i + j];
            v = v * 16 + (unsigned)(c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : 0);
        }
        pb[i] = (uint8_t)v;
    }
    if (takt_chain_link(pb, (const uint8_t *)line, (size_t)(h - line), out) != 0) return 2;
    takt_hex32(out, hex);
    if (strncmp(h + 9, hex, 64) != 0) return 3;
    memcpy(prev_hex, hex, 65);
    return 0;
}

int takt_trace_open(takt_trace_t *t, const char *path, const char *cell) {
    memset(t, 0, sizeof *t);
    memcpy(t->prev, ZERO, 65);
    snprintf(t->cell, sizeof t->cell, "%s", cell);
    /* resume the chain: last complete line of an existing file */
    FILE *f = fopen(path, "r");
    if (f) {
        char line[TAKT_TRACE_LINE_MAX], last[TAKT_TRACE_LINE_MAX] = "";
        while (fgets(line, sizeof line, f)) if (strchr(line, '\n')) memcpy(last, line, sizeof last);
        fclose(f);
        unsigned long long seq;
        char hash[65];
        if (last[0] && takt_trace_get_u(last, "seq", &seq) == 0 && takt_trace_get_s(last, "hash", hash, sizeof hash) == 0) {
            t->seq = seq + 1;
            memcpy(t->prev, hash, 65);
        }
    }
    t->fd = open(path, O_WRONLY | O_APPEND | O_CREAT, 0644);
    return t->fd < 0 ? errno : 0;
}

int takt_trace_append(takt_trace_t *t, const takt_trace_rec_t *r) {
    if (t->fd < 0) return EBADF;
    char line[TAKT_TRACE_LINE_MAX], hex[65];
    int k = takt_trace_format(line, sizeof line, t->cell, t->seq, t->prev, r, hex);
    if (k < 0) return EOVERFLOW;
    if (write(t->fd, line, (size_t)k) != k) return errno ? errno : EIO;
    t->seq++;
    memcpy(t->prev, hex, 65);
    memcpy(t->last, line, (size_t)k);
    t->last_len = k;
    return 0;
}

int takt_trace_next(takt_trace_t *t, const takt_trace_rec_t *r) {
    char hex[65];
    int k = takt_trace_format(t->last, sizeof t->last, t->cell, t->seq, t->prev, r, hex);
    if (k < 0) return EOVERFLOW;
    t->last_len = k;
    t->seq++;
    memcpy(t->prev, hex, 65);
    return 0;
}
