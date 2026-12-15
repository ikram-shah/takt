# QNX code tour

Short excerpts of the QNX-specific parts of Takt, each with its file, function and line range in this repo. Lines are quoted unchanged.

## (a) takt-mgr's resource manager: every step arrives as a `devctl()` on `/dev/takt`

`qnx/src/takt_mgr.c`, `io_devctl`, lines 407–421:

```c
static int io_devctl(resmgr_context_t *ctp, io_devctl_t *msg, RESMGR_OCB_T *ocb) {
    int status = iofunc_devctl_default(ctp, msg, ocb);
    if (status != _RESMGR_DEFAULT) return status;

    void *data = _DEVCTL_DATA(msg->i);
    size_t in = msg->i.nbytes;
    takt_reply_t reply;
    int rc;
    uint64_t now = now_ms();
    if (lease_held) lease_sync();   /* frozen and resumed? learn that the lease lapsed before judging anything */
    takt_state_t before = core.state;
    const char *ev = "";
    int tverdict = -1, tscore = -1;

    switch (msg->i.dcmd) {
```

`qnx/src/takt_mgr.c`, `main`, lines 811–811:

```c
    io_funcs.devctl = io_devctl;
```

`io_devctl()` is the handler for every `devctl()` a client sends to `/dev/takt`: BEGIN, RESULT, HEARTBEAT, CHECK and RELEASE each have a case. The reply to the message *is* Takt's decision, so the AI is blocked until Takt answers. Line 811 wires the handler into the resource manager.

## (b) The security-policy checks on RESULT, RELEASE and CONFIG

`qnx/src/takt_mgr.c`, `policy_allows / result_sender_allowed`, lines 201–210:

```c
static int policy_allows(resmgr_context_t *ctp, secpol_permission_t *perm) {
    if (policy_mode == 1) return perm && secpol_check_permission(&ctp->info, my_type, perm) == 0;
    return policy_mode == 0;   /* no policy at all: RELEASE / CONFIG fall back to the operator-uid rule alone */
}
/* RESULT (a verdict handed to takt-mgr from outside) is accepted only from the checker's own policy type
 * (takt:result, held by takt_checker_t). Fail closed: no policy, a failed type switch, or a policy without the
 * permission all refuse, so the AI can never hand Takt its own verdict. */
static int result_sender_allowed(resmgr_context_t *ctp) {
    return policy_mode == 1 && perm_result && secpol_check_permission(&ctp->info, my_type, perm_result) == 0;
}
```

`qnx/src/takt_mgr.c`, `io_devctl (RESULT)`, lines 438–447:

```c
        if (in < sizeof(takt_result_t)) return EINVAL;
        takt_result_t r = ((takt_result_msg_t *)data)->result;
        ev = "result";
        if (!result_sender_allowed(ctp)) {   /* before anything else: an unauthorised verdict is not even looked at */
            static const char *VN[] = {"WORKED", "RECOVERABLE", "FAILED", "UNSURE", "NO_EVIDENCE"};
            n_result_refused++;
            takt_trace_rec_t t = {r.job_id, trace_step_no++, r.segment, "result", r.verdict <= TAKT_V_MAX ? VN[r.verdict] : "",
                                  -1, "refused", -1, "not_authorised", takt_state_name(core.state), ""};
            trace_put(&t);
            logf_("RESULT refused (not_authorised): job %u seg %u: only the checker's policy type may send a verdict",
```

`qnx/src/takt_mgr.c`, `io_devctl (RELEASE)`, lines 502–507:

```c
            if (!policy_allows(ctp, perm_release)) {   /* uid 0 is not enough: the client's type must hold it */
                n_release_denied++;
                n_policy_denied++;
                logf_("RELEASE refused by the security policy (client type lacks takt:release)");
                return EPERM;
            }
```

`qnx/src/takt_mgr.c`, `ctl_devctl (CONFIG)`, lines 623–628:

```c
        if (!policy_allows(ctp, perm_configure)) {
            n_config_denied++;
            n_policy_denied++;
            logf_("CONFIG refused by the security policy (client type lacks takt:configure)");
            return EPERM;
        }
```

Each check calls `secpol_check_permission()` against the client's security type, not its user ID, so root without the right type is refused. RESULT (a verdict) is accepted only from the checker's type; with no policy loaded, every RESULT is refused (fail closed).

## (c) The kernel timer, its pulse, and the handler that turns a missed heartbeat into HOLD

`qnx/src/takt_mgr.c`, `main`, lines 845–859:

```c
    /* watchdog: periodic timer -> pulse on our own channel -> watchdog_pulse() */
    int code = pulse_attach(dpp, MSG_FLAG_ALLOC_PULSE, 0, watchdog_pulse, NULL);
    if (code == -1) { perror("pulse_attach"); return 1; }
    int coid = message_connect(dpp, MSG_FLAG_SIDE_CHANNEL);
    if (coid == -1) { perror("message_connect"); return 1; }
    struct sigevent ev;
    /* the pulse carries its own priority: the thread that receives it runs at wd_prio while it handles
     * the tick, so work at normal priority (10) or a client at 15 cannot delay HOLD_SAFE */
    SIGEV_PULSE_INIT(&ev, coid, wd_prio > 0 ? wd_prio : SIGEV_PULSE_PRIO_INHERIT, code, 0);
    timer_t tid;
    if (timer_create(CLOCK_MONOTONIC, &ev, &tid) == -1) { perror("timer_create"); return 1; }
    struct itimerspec its;
    its.it_value.tv_sec = its.it_interval.tv_sec = tick_ms / 1000;
    its.it_value.tv_nsec = its.it_interval.tv_nsec = (long)(tick_ms % 1000) * 1000000L;
    if (timer_settime(tid, 0, &its, NULL) == -1) { perror("timer_settime"); return 1; }
```

`qnx/src/takt_mgr.c`, `watchdog_pulse`, lines 680–688:

```c
static int watchdog_pulse(message_context_t *ctp, int code, unsigned flags, void *handle) {
    (void)ctp; (void)code; (void)flags; (void)handle;
    takt_state_t before = core.state;
    lease_sync();   /* renew first: if it lapsed while we were frozen, that is the reason we hold */
    uint32_t actions = takt_tick(&core, now_ms());
    if (core.state != before && core.reason != TAKT_R_LEASE) trace_after(takt_reason_name(core.reason), -1, -1, before);
    if (actions || core.n_transitions != logged_transitions) apply(actions);
    return 0;
}
```

A `CLOCK_MONOTONIC` timer delivers a pulse to Takt's own channel on every tick, at its own priority. The handler calls `takt_tick()`, which forces HOLD_SAFE when heartbeats stop or the step's time is up. The AI doesn't have to do anything for this to happen.

## (d) takt-mgr and the AI run as separate processes

`demo/story.sh`, `(top level) step 2`, lines 62–63:

```sh
(./plc-sim > plc.log 2>&1 &); sleep 1; (./slm -b 0 -R 60/min -n /dev/slm-story slm.xml > slm.log 2>&1 &); sleep 2
(./takt-bridge -u 1000 > bridge.log 2>&1 &); sleep 1"
```

`qnx/src/takt_bridge.c`, `main`, lines 213–216:

```c
    if (uid >= 0) {
        struct passwd *pw = getpwuid((uid_t)uid);
        if (setgid(pw ? pw->pw_gid : (gid_t)uid) != 0 || setuid((uid_t)uid) != 0) { perror("setuid"); return 1; }
    }
```

`qnx/src/takt_mgr.c`, `drop_abilities`, lines 711–714:

```c
    if (secpol_transition_type(NULL, NULL, 0) == 0) {
        policy_mode = 1;
        my_type = secpol_type_id();
        if (run_uid >= 0 && (setgid((gid_t)run_uid) != 0 || setuid((uid_t)run_uid) != 0))
```

On the guest, plc-sim, takt-mgr (under slm) and takt-bridge start as separate processes. The AI talks to Takt only through takt-bridge, which drops to uid 1000 before serving it. takt-mgr switches to its own security-policy type after set-up, so each process has its own protected memory and its own permissions.

## (e) The slm entry that restarts takt-mgr

`demo/story.sh`, `(top level) step 2`, lines 53–60:

```xml
<SLM:system>
  <SLM:component name=\"takt-mgr\">
    <SLM:command>$G/takt-mgr</SLM:command>
    <SLM:args>-t 20 -I -T $TD/story.jsonl</SLM:args>
    <SLM:repair>restart</SLM:repair>
    <SLM:stderr iomode=\"a\">$G/mgr.log</SLM:stderr>
  </SLM:component>
</SLM:system>
```

QNX's System Launch and Monitor (slm) restarts takt-mgr on any abnormal exit (`repair=restart`). The `slm` binary comes from your own SDP at run time; it isn't in this repo.

## (f) Coming back latched in HOLD after a restart

`qnx/src/takt_mgr.c`, `main`, lines 909–919:

```c
    if (lease_ms) {   /* take the lease over: if the previous takt-mgr left mid-job, start held (never auto-resume) */
        takt_plc_msg_t m;
        memset(&m, 0, sizeof m);
        if (plc_devctl(TAKT_PLC_TAKEOVER, &m, sizeof m, "takeover") == EOK && m.status.lease_latched) {
            takt_state_t before = core.state;
            takt_force_hold(&core, TAKT_R_RESTART);
            logf_("restart: the cell was mid-job when the previous takt-mgr left; HOLD_SAFE until operator release (job 0)");
            trace_after("restart", -1, -1, before);
            log_transitions();
        }
    }
```

A restarted takt-mgr takes over the cell's lease. If the previous takt-mgr left mid-job, the cell controller reports the lease as latched and Takt starts in HOLD_SAFE (reason `restart`). It never resumes the job by itself: only an operator release does.
