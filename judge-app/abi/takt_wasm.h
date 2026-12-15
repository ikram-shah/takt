/* Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
/* takt_wasm.h: the browser ABI for Takt's decision core (version 1).
 *
 * The judge app loads core/takt_core.wasm and calls only these functions.
 * On the host, wasm_api.c implements them by calling Takt's real decision code
 * (the same functions takt-mgr calls when a devctl arrives). Nothing here may
 * re-implement a decision: the shim only translates arguments.
 *
 * Time is always passed in (milliseconds since reset). The core must not read a
 * clock inside the browser build, so every run is deterministic and replayable.
 *
 * What the browser can't show: on QNX, who may RELEASE or CONFIG is decided by
 * the kernel's security policy (secpol). In the browser there is no kernel, so
 * the caller's role is passed in and the page says so next to that scenario.
 */
#ifndef TAKT_WASM_H
#define TAKT_WASM_H
#include <stdint.h>

#define TAKT_WASM_ABI 1u

/* decision / reply codes returned by every call */
enum takt_wasm_reply {
    TW_COMMIT    = 0,  /* verified checkpoint */
    TW_RECOVER   = 1,  /* compensating recovery allowed: retry from last checkpoint */
    TW_HOLD      = 2,  /* stop the line, escalate to a person */
    TW_ACK       = 3,  /* accepted, no decision yet (BEGIN, HB) */
    TW_REFUSED   = 4,  /* request not allowed (e.g. AI tries to release a hold) */
    TW_DUPLICATE = 5,  /* action ID already decided; no second effect */
    TW_RELEASED  = 6   /* hold released by an authorised operator */
};

/* outcome reported by the checker */
enum takt_wasm_outcome { TW_FAIL = 0, TW_OK = 1, TW_NO_EVIDENCE = 2 };

/* caller role for RELEASE (see the secpol note above) */
enum takt_wasm_role { TW_ROLE_AI = 0, TW_ROLE_OPERATOR = 1 };

uint32_t takt_wasm_abi(void);                               /* returns TAKT_WASM_ABI */

/* reset the core with the same configuration takt-mgr uses at start-up.
 * retry_budget: retries allowed per step; takt_ms: beat length;
 * hb_timeout_ms: watchdog limit; evidence_max_age_ms: freshness limit;
 * commit_threshold / fail_threshold: checker score thresholds (0..1). */
int32_t takt_wasm_reset(uint32_t retry_budget, uint32_t takt_ms, uint32_t hb_timeout_ms,
                        uint32_t evidence_max_age_ms, float commit_threshold, float fail_threshold);

int32_t takt_wasm_begin (uint32_t now_ms, uint32_t action_id, uint32_t step);
int32_t takt_wasm_result(uint32_t now_ms, uint32_t action_id, int32_t outcome,
                         float score, uint32_t evidence_age_ms);
int32_t takt_wasm_hb    (uint32_t now_ms);
int32_t takt_wasm_tick  (uint32_t now_ms);                  /* watchdog check */
int32_t takt_wasm_release(uint32_t now_ms, int32_t role);

/* about the last reply */
uint32_t    takt_wasm_reason(void);          /* reason code, see takt_wasm_reason_text */
const char *takt_wasm_reason_text(uint32_t reason);  /* NUL-terminated, from the real enum names */
uint32_t    takt_wasm_retries_left(void);
uint32_t    takt_wasm_state(void);           /* 0 idle, 1 running, 2 held */

/* the core's own trace link, so the browser verifies with Takt's code:
 * out32 = link(prev32, record bytes). Optional: if absent, the page uses
 * SHA-256(prev || record) and says so. */
void     takt_wasm_chain_link(const uint8_t *prev32, const uint8_t *rec, uint32_t len, uint8_t *out32);

/* scratch memory for the page to pass record bytes in */
uint8_t *takt_wasm_buf(uint32_t len);

#endif
