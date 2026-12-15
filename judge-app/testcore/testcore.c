/* Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
/* TEST DOUBLE. NOT TAKT'S CODE. Never ship this file or its .wasm.
 *
 * It exists only to test the judge app's ABI, loader and scenario runner in the
 * cloud before the host builds core/takt_core.wasm from Takt's real source.
 * It follows the documented design (devpost.md "What Takt does"), freestanding C.
 */
#include <stdint.h>
#include "../abi/takt_wasm.h"

enum { R_NONE, R_VERIFIED, R_RETRY_IN_BUDGET, R_BUDGET_SPENT, R_DEADLINE, R_WATCHDOG,
       R_NO_EVIDENCE, R_STALE_EVIDENCE, R_UNSURE, R_DUP_ACTION, R_NOT_AUTHORISED,
       R_OPERATOR_RELEASE, R_HELD, R_STARTED, R_HEARTBEAT, R_UNKNOWN_ACTION };
static const char *RT[] = {"none","verified","retry_in_budget","budget_spent","deadline",
  "watchdog","no_evidence","stale_evidence","unsure","duplicate_action","not_authorised",
  "operator_release","held","started","heartbeat","unknown_action"};

static uint32_t budget, takt_ms, hb_to, ev_max, retries_left, state, reason;
static uint32_t step_start, last_hb, cur_action, have_action;
static float thr_ok, thr_fail;
static uint32_t done_ids[256]; static uint32_t n_done;
static uint8_t scratch[65536];

uint32_t takt_wasm_abi(void){ return TAKT_WASM_ABI; }
uint8_t *takt_wasm_buf(uint32_t len){ return len <= sizeof scratch ? scratch : 0; }

int32_t takt_wasm_reset(uint32_t rb, uint32_t tm, uint32_t hb, uint32_t ev, float ok, float fail){
  budget=rb; takt_ms=tm; hb_to=hb; ev_max=ev; thr_ok=ok; thr_fail=fail;
  retries_left=rb; state=0; reason=R_NONE; n_done=0; have_action=0; last_hb=0; step_start=0;
  return TW_ACK;
}
static int seen(uint32_t id){ for(uint32_t i=0;i<n_done;i++) if(done_ids[i]==id) return 1; return 0; }
static void mark(uint32_t id){ if(n_done<256) done_ids[n_done++]=id; }
static int32_t hold(uint32_t r){ state=2; reason=r; return TW_HOLD; }

int32_t takt_wasm_begin(uint32_t now, uint32_t id, uint32_t step){
  (void)step;
  if(state==2){ reason=R_HELD; return TW_REFUSED; }
  if(seen(id)){ reason=R_DUP_ACTION; return TW_DUPLICATE; }
  if(!have_action || state==0){ step_start=now; retries_left=budget; }
  cur_action=id; have_action=1; state=1; last_hb=now; reason=R_STARTED; return TW_ACK;
}
int32_t takt_wasm_hb(uint32_t now){ last_hb=now; reason=R_HEARTBEAT; return TW_ACK; }
int32_t takt_wasm_tick(uint32_t now){
  if(state==1 && now-last_hb > hb_to) return hold(R_WATCHDOG);
  reason=R_NONE; return TW_ACK;
}
int32_t takt_wasm_result(uint32_t now, uint32_t id, int32_t out, float score, uint32_t age){
  if(state==2){ reason=R_HELD; return TW_REFUSED; }
  if(seen(id)){ reason=R_DUP_ACTION; return TW_DUPLICATE; }
  if(!have_action || id!=cur_action){ reason=R_UNKNOWN_ACTION; return TW_REFUSED; }
  mark(id); last_hb=now;
  if(out==TW_NO_EVIDENCE) return hold(R_NO_EVIDENCE);
  if(age > ev_max) return hold(R_STALE_EVIDENCE);
  if(out==TW_OK && score>=thr_ok){ state=0; reason=R_VERIFIED; return TW_COMMIT; }
  if(score>thr_fail && score<thr_ok) return hold(R_UNSURE);
  if(now-step_start >= takt_ms) return hold(R_DEADLINE);
  if(retries_left==0) return hold(R_BUDGET_SPENT);
  retries_left--; reason=R_RETRY_IN_BUDGET; return TW_RECOVER;
}
int32_t takt_wasm_release(uint32_t now, int32_t role){
  (void)now;
  if(state!=2){ reason=R_NONE; return TW_REFUSED; }
  if(role!=TW_ROLE_OPERATOR){ reason=R_NOT_AUTHORISED; return TW_REFUSED; }
  state=0; have_action=0; reason=R_OPERATOR_RELEASE; return TW_RELEASED;
}
uint32_t takt_wasm_reason(void){ return reason; }
const char *takt_wasm_reason_text(uint32_t r){ return r < sizeof RT/sizeof RT[0] ? RT[r] : "?"; }
uint32_t takt_wasm_retries_left(void){ return retries_left; }
uint32_t takt_wasm_state(void){ return state; }
