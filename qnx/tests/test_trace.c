/* test_trace.c — unit tests for the append-only hash-chained trace. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 * usage: test_trace [scratch_dir]  (default /tmp) */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "takt_trace.h"

static int n_pass, n_fail, cur_failed;
static const char *cur, *dir = "/tmp";
#define CHECK(cond)                                                                    \
    do {                                                                               \
        if (!(cond) && !cur_failed) {                                                  \
            printf("FAIL %s: line %d: %s\n", cur, __LINE__, #cond);                    \
            cur_failed = 1;                                                            \
        }                                                                              \
    } while (0)
#define RUN(name)                                                                      \
    do {                                                                               \
        cur = #name; cur_failed = 0; name();                                           \
        if (cur_failed) n_fail++; else { n_pass++; printf("PASS %s\n", #name); }       \
    } while (0)

static const char Z[65] = "0000000000000000000000000000000000000000000000000000000000000000";
static takt_trace_rec_t rec(uint32_t step, const char *event, const char *action, const char *state) {
    takt_trace_rec_t r = {7, step, step % 3, event, "WORKED", 1000, action, -1, "worked", state, ""};
    return r;
}

static void sha256_vectors(void) {   /* FIPS 180-4 examples */
    char h[65];
    takt_sha256_hex("", 0, h);
    CHECK(!strcmp(h, "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"));
    takt_sha256_hex("abc", 3, h);
    CHECK(!strcmp(h, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"));
    const char *m = "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
    takt_sha256_hex(m, strlen(m), h);
    CHECK(!strcmp(h, "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"));
    static char a[1000000];
    memset(a, 'a', sizeof a);
    takt_sha256_hex(a, sizeof a, h);
    CHECK(!strcmp(h, "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0"));
}

/* build a 3-record chain in memory */
static char L[3][TAKT_TRACE_LINE_MAX];
static void chain3(void) {
    char prev[65]; memcpy(prev, Z, 65);
    const char *ev[3] = {"begin", "check", "outcome"}, *ac[3] = {"run", "done", ""}, *stt[3] = {"RUN", "DONE", "DONE"};
    for (int i = 0; i < 3; i++) {
        takt_trace_rec_t r = rec((uint32_t)i, ev[i], ac[i], stt[i]);
        char h[65];
        takt_trace_format(L[i], sizeof L[i], "/dev/takt", (uint64_t)i, prev, &r, h);
        memcpy(prev, h, 65);
    }
}
static void format_is_one_json_line(void) {
    chain3();
    for (int i = 0; i < 3; i++) {
        size_t n = strlen(L[i]);
        CHECK(n > 0 && L[i][0] == '{' && L[i][n - 1] == '\n' && L[i][n - 2] == '}');
        CHECK(strchr(L[i], '\n') == L[i] + n - 1);
    }
    char s[80]; unsigned long long u;
    CHECK(takt_trace_get_s(L[1], "action", s, sizeof s) == 0 && !strcmp(s, "done"));
    CHECK(takt_trace_get_u(L[2], "seq", &u) == 0 && u == 2);
    CHECK(takt_trace_get_s(L[0], "prev", s, sizeof s) == 0 && !strcmp(s, Z));
}
static void chain_verifies(void) {
    chain3();
    char prev[65]; memcpy(prev, Z, 65);
    for (int i = 0; i < 3; i++) CHECK(takt_trace_verify_line(L[i], prev) == 0);
}
static void edit_detected(void) {
    chain3();
    char *p = strstr(L[1], "\"action\":\"done\"");
    CHECK(p != NULL);
    if (p) memcpy(p + 10, "comm", 4);   /* "done" -> "comm": an edited record */
    char prev[65]; memcpy(prev, Z, 65);
    CHECK(takt_trace_verify_line(L[0], prev) == 0);
    CHECK(takt_trace_verify_line(L[1], prev) == 3);
}
static void delete_detected(void) {
    chain3();
    char prev[65]; memcpy(prev, Z, 65);
    CHECK(takt_trace_verify_line(L[0], prev) == 0);
    CHECK(takt_trace_verify_line(L[2], prev) == 2);   /* record 1 suppressed */
}
static void reorder_detected(void) {
    chain3();
    char prev[65]; memcpy(prev, Z, 65);
    CHECK(takt_trace_verify_line(L[1], prev) == 2);
}
static void garbage_line_rejected(void) {
    char prev[65]; memcpy(prev, Z, 65);
    CHECK(takt_trace_verify_line("not json\n", prev) == 1);
    CHECK(takt_trace_verify_line("{\"prev\":\"x\",\"hash\":\"y\"}\n", prev) == 1);
}
/* found by tests/fuzz_trace.c: text after the hash is not covered by it, so a line carrying any must be rejected */
static void text_after_hash_rejected(void) {
    chain3();
    char prev[65]; memcpy(prev, Z, 65);
    char bad[TAKT_TRACE_LINE_MAX + 32];
    size_t n = strlen(L[0]);
    memcpy(bad, L[0], n - 2);                                  /* drop the closing "}\n" */
    snprintf(bad + n - 2, sizeof bad - (n - 2), ",\"outcome\":\"done\"}\n");
    CHECK(takt_trace_verify_line(bad, prev) == 1);
    CHECK(takt_trace_verify_line(L[0], prev) == 0);           /* the original still verifies */
}
static void file_append_and_resume(void) {
    char path[256];
    snprintf(path, sizeof path, "%s/test_trace_%d.jsonl", dir, (int)getpid());
    unlink(path);
    takt_trace_t t;
    CHECK(takt_trace_open(&t, path, "/dev/takt") == 0);
    takt_trace_rec_t r = rec(0, "begin", "run", "RUN");
    CHECK(takt_trace_append(&t, &r) == 0);
    CHECK(takt_trace_append(&t, &r) == 0);
    close(t.fd);
    takt_trace_t t2;   /* a restarted takt-mgr continues the same chain */
    CHECK(takt_trace_open(&t2, path, "/dev/takt") == 0);
    CHECK(t2.seq == 2 && !strcmp(t2.prev, t.prev));
    CHECK(takt_trace_append(&t2, &r) == 0);
    close(t2.fd);
    FILE *f = fopen(path, "r");
    CHECK(f != NULL);
    char line[TAKT_TRACE_LINE_MAX], prev[65]; memcpy(prev, Z, 65);
    int n = 0, bad = 0;
    while (f && fgets(line, sizeof line, f)) { n++; if (takt_trace_verify_line(line, prev) != 0) bad++; }
    if (f) fclose(f);
    CHECK(n == 3 && bad == 0);
    unlink(path);
}

/* the link the browser runs (takt_chain_link, also used by takt_trace_verify_line) reproduces every record's hash
 * from the previous link's 32 bytes; one flipped byte, or the wrong previous link, gives a different value */
static void chain_link_matches_records(void) {
    chain3();
    uint8_t prev[32] = {0}, out[32];
    for (int i = 0; i < 3; i++) {
        const char *h = strstr(L[i], ",\"hash\":\"");
        size_t n = (size_t)(h - L[i]);
        char hex[65];
        CHECK(takt_chain_link(prev, (const uint8_t *)L[i], n, out) == 0);
        takt_hex32(out, hex);
        CHECK(!strncmp(hex, h + 9, 64));
        char bad[TAKT_TRACE_LINE_MAX]; memcpy(bad, L[i], n); bad[n / 2] ^= 1;
        uint8_t o2[32];
        takt_chain_link(prev, (const uint8_t *)bad, n, o2);
        CHECK(memcmp(o2, out, 32) != 0);
        uint8_t wrong[32]; memcpy(wrong, prev, 32); wrong[0] ^= 1;
        CHECK(takt_chain_link(wrong, (const uint8_t *)L[i], n, o2) == 1);
        memcpy(prev, out, 32);
    }
}
int main(int argc, char **argv) {
    if (argc > 1) dir = argv[1];
    RUN(sha256_vectors);
    RUN(format_is_one_json_line);
    RUN(chain_verifies);
    RUN(edit_detected);
    RUN(delete_detected);
    RUN(reorder_detected);
    RUN(garbage_line_rejected);
    RUN(text_after_hash_rejected);
    RUN(file_append_and_resume);
    RUN(chain_link_matches_records);
    printf("test_trace: %d passed, %d failed\n", n_pass, n_fail);
    return n_fail;
}
