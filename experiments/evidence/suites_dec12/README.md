# Full suites, 12 Dec 2026 (after the inherited-connection change, `8361212`; takt-mgr from `72a2362`)

| image | PASS | FAIL | exit codes |
|---|---|---|---|
| plain aarch64le | **175** | 0 | unit, integration, mac bridge, Python client, plugin, priority control: all 0 |
| plain x86_64 | **175** | 0 | all 0 |
| security policy aarch64le (md5 `87f7b655…` booted = built) | **171** | 0 | all 0 |
| security policy x86_64 (md5 `f4b91f28…` booted = built) | **171** | 0 | all 0 |

Both new tests run on all four: `result_ai_refused_then_checker_decides` (the checker task) and
`inherited_connection_refused` (Q6). On the plain images there is no policy, so RESULT is refused for every sender
(the checker's too) and an inherited connection held by a root process passes CONFIG and RELEASE — root cannot be
told from the operator without the policy; uid 1000 is refused. Under the policy every inherited CONFIG, RESULT and
RELEASE is refused. The plain images run 4 more tests than the policy images, as before: freezing takt-mgr and cutting
its link (powers the policy rightly denies the operator type), and the two kill-and-restart tests (on the policy image
the restarter would have to start takt-mgr's policy type; the supervisor-fault campaign covers them).
Pass/fail only; no timing.
