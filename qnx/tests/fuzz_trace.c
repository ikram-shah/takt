/* fuzz_trace.c — deterministic mutation fuzzer for the trace parser and verifier (host build, run under ASan+UBSan).
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 *
 * Starts from real records (takt_trace_format) and mutates them: byte flips, truncation, insertions of quotes,
 * braces, digits and very long runs, field-name collisions. For each input it calls takt_trace_verify_line,
 * takt_trace_get_s (with tiny and normal buffers) and takt_trace_get_u. Checks:
 *   - nothing crashes or trips a sanitizer;
 *   - a mutated line that differs from the original never verifies against the original's prev hash;
 *   - get_s always NUL-terminates within the buffer it was given.
 * usage: fuzz_trace [iterations] [seed]     (exit 0 = no finding)
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "takt_trace.h"

static uint64_t s = 88172645463325252ull;
static uint32_t rnd(void) { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return (uint32_t)(s >> 11); }
static uint32_t rn(uint32_t n) { return n ? rnd() % n : 0; }

static const char *KEYS[] = {"seq", "cell", "job", "step", "seg", "event", "verdict", "score_milli", "action", "to",
                             "reason", "state", "outcome", "prev", "hash", "", "x\"y", "jobs"};
static const char *JUNK[] = {"\"", "\\", "{", "}", ":", ",", "\"hash\":\"", "\"job\":", "-", "99999999999999999999999",
                             "\n", "\0", "nan", "\"\"", "0000000000000000000000000000000000000000000000000000000000000000"};

int main(int argc, char **argv) {
    long iters = argc > 1 ? atol(argv[1]) : 200000;
    if (argc > 2) s = strtoull(argv[2], NULL, 10) | 1;
    char base[4][TAKT_TRACE_LINE_MAX], prev[4][65];
    const char *Z = "0000000000000000000000000000000000000000000000000000000000000000";
    {   /* a small real chain: begin, check, outcome, config */
        const char *ev[4] = {"begin", "check", "outcome", "config"};
        char p[65]; memcpy(p, Z, 65);
        for (int i = 0; i < 4; i++) {
            takt_trace_rec_t r = {7, (uint32_t)i, 1, ev[i], i == 1 ? "WORKED" : "", i == 1 ? 1000 : -1,
                                  i == 1 ? "commit" : "run", i == 1 ? 2 : -1, "worked", "COMMIT", i == 2 ? "done" : ""};
            char h[65];
            memcpy(prev[i], p, 65);
            if (takt_trace_format(base[i], sizeof base[i], "/dev/takt", (uint64_t)i, p, &r, h) <= 0) return 2;
            memcpy(p, h, 65);
        }
    }
    long findings = 0, verified_mutants = 0;
    char buf[TAKT_TRACE_LINE_MAX * 2];
    for (long it = 0; it < iters; it++) {
        int b = (int)rn(4);
        size_t n = strlen(base[b]);
        memcpy(buf, base[b], n + 1);
        int muts = 1 + (int)rn(4);
        for (int m = 0; m < muts; m++) {
            size_t len = strlen(buf);
            switch (rn(6)) {
            case 0: if (len) buf[rn((uint32_t)len)] ^= (char)(1u << rn(8)); break;                   /* bit flip */
            case 1: if (len) buf[rn((uint32_t)len)] = '\0'; break;                                     /* truncate */
            case 2: {                                                                                  /* insert junk */
                const char *j = JUNK[rn(sizeof JUNK / sizeof *JUNK)];
                size_t jl = strlen(j), at = rn((uint32_t)len + 1);
                if (len + jl + 1 < sizeof buf) { memmove(buf + at + jl, buf + at, len - at + 1); memcpy(buf + at, j, jl); }
                break; }
            case 3: {                                                                                  /* long run */
                size_t at = rn((uint32_t)len + 1), k = 1 + rn(300);
                if (len + k + 1 < sizeof buf) { memmove(buf + at + k, buf + at, len - at + 1); memset(buf + at, rn(2) ? '9' : 'a', k); }
                break; }
            case 4: if (len > 2) { size_t a = rn((uint32_t)len), c = rn((uint32_t)len); char t = buf[a]; buf[a] = buf[c]; buf[c] = t; } break;
            default: if (len) buf[rn((uint32_t)len)] = (char)rn(256); break;                          /* random byte */
            }
        }
        char p[65]; memcpy(p, prev[b], 65);
        int rc = takt_trace_verify_line(buf, p);
        size_t bl = strlen(buf);
        int same = strcmp(buf, base[b]) == 0 || (bl + 1 == n && !strncmp(buf, base[b], bl) && base[b][bl] == '\n');
        if (rc == 0 && !same) {   /* (a record differing only by its framing newline is the same record) */
            /* a different line verified against the original's prev hash: the chain would not detect this edit */
            verified_mutants++;
            fprintf(stderr, "finding: mutated line verified: %.120s\n", buf);
            findings++;
        }
        for (int k = 0; k < 3; k++) {
            char out[8], big[256];
            const char *key = KEYS[rn(sizeof KEYS / sizeof *KEYS)];
            memset(out, 'Z', sizeof out);
            size_t on = rn(2) ? sizeof out : 1 + rn(sizeof out);
            if (takt_trace_get_s(buf, key, out, on) == 0 && memchr(out, '\0', on) == NULL) {   /* found => terminated */
                fprintf(stderr, "finding: get_s not terminated\n");
                findings++;
            }
            takt_trace_get_s(buf, key, big, sizeof big);
            unsigned long long v;
            takt_trace_get_u(buf, key, &v);
        }
    }
    printf("fuzz_trace: %ld inputs, %ld findings (mutants that verified: %ld)\n", iters, findings, verified_mutants);
    return findings ? 1 : 0;
}
