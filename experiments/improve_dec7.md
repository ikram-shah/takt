# Improve, 7 Dec 2026: repo study, kernel-enforced tamper-proofing, codelab, fixes

Pass/fail and counts of our own code only: no QNX
timing figures and no comparison with any other OS. All of this ran alongside the 100k fault campaign
([`fault_campaign_100k.md`](fault_campaign_100k.md)). The campaign guests were not touched; every new test ran on
separate guests.

| item | status | where |
|---|---|---|
| 1. Study six open QNX hackathon repos | **done** | [`docs/LEARNINGS.md`](../docs/LEARNINGS.md) |
| 2a. Security policy: only the operator type can change the checker/thresholds; tamper attempts rerun under it | **done** (aarch64le secure image) | [`qnx/SECPOL.md`](../qnx/SECPOL.md), [`qnx/evidence/aarch64/secpol/`](../qnx/evidence/aarch64/secpol/README.md) |
| 2b. Codelab, tested end to end from a clean folder | **done** | [`docs/codelab.md`](../docs/codelab.md) |
| 2c. Code quality / test / robustness fixes | **done** (list below) | |
| Tests on both guests | **103 passed, 0 failed on each** (aarch64le and x86_64, plain images), and **103/103 on the secure image** | `qnx/evidence/*/test_run_dec7.log`, `qnx/evidence/aarch64/secpol/v2-suite.txt` |

## 1. Repo study

- **Six repositories, licences noted:**
  - qnx-blueprint and qsplintnx: Apache-2.0;
  - pulse-studio, elixir-qnx and air-quality-sensor: MIT;
  - vcockpit: GPL-2.0-or-later code and CC-BY-4.0 docs.
- **No code copied.** They are cloned read-only under `~/Desktop/ws/qnx/refs/`, outside the repo.
- **What we took from them:**
  - from qsplintnx, a control node on its own typed channel;
  - from qnx-blueprint, the learn → check → secure order, proof by md5 of the loaded policy, and a second reader
    running the codelab;
  - from qsplintnx's CI, host CI with sanitizers and a fuzzer;
  - "must hold" lines in codelab steps.
- **What to avoid:** shipping a learned policy unreviewed, mislabelling who enforced a refusal, timing claims, and
  GPL code.
- **Section 8 of LEARNINGS records what *we* hit** while applying it:
  - `mkqnximage` needs `LC_ALL=C`;
  - develop-mode pitfalls;
  - learned shell powers that must be stripped;
  - root signals root;
  - inherited connections bypass `channel_connect`.

## 2a. Kernel-enforced tamper-proofing

**Change:**
- `takt-mgr` serves the checker and its thresholds on `/dev/taktN/ctl`, a **separate channel**. A security policy
  types that channel `takt_ctl_t`, and only the operator type `takt_ops_t` may connect to it.
- RELEASE and CONFIG also need `takt:release` / `takt:configure`. takt-mgr checks these with
  `secpol_check_permission` against the client's kernel-assigned type, so uid 0 alone is not enough.
- The AI type `takt_ai_t` may reach only the supervisor's data channel, TCP and pipes.
- takt-mgr and plc-sim switch to policy "run" types, then to their own uids (610/611) after set-up.
- New operator tool: `takt-ctl`.
- Policy = learned base system + hand-written `qnx/secpol/takt.secpol`, joined by `make_policy.py`. The join drops
  every learned Takt rule and strips 5 learned Takt powers from base types, including the ssh shell's learned
  `takt:release`.

**Results (aarch64le, `mkqnximage --secpol=secure`, policy v2):**

| check | result |
|---|---|
| policy the kernel runs = policy we compiled | md5 `b49d02a9…` on host and in `/proc/boot/secpol.bin`; no secpolgenerate running |
| full suite on the secure image | **103 passed, 0 failed** |
| typed AI, uid 1000: 11 attacks × 200 | **2,200 / 2,200 refused** (EPERM) |
| typed AI, **root**: 11 attacks × 200 | **2,200 / 2,200 refused** (EPERM) |
| operator type (positive control) | configure, release, PLC succeed; impostor attach and type switch refused |
| secured fault campaign, AI uid 1000 (`-S -K`) | 600 trials, 469 injected faults, **0 unsafe**, 1,722 / 1,722 policy attacks refused, trace tampered 0 / 287 |
| secured fault campaign, AI **root** (`-S -K -r`) | 600 trials, 455 injected faults, **0 unsafe**, 1,590 / 1,590 policy attacks refused, trace tampered 0 / 265 |
| all 8 cell traces of those campaigns | verified independently (`trace_verify.py`) |

**Negative control, the same tools without a policy** (fresh plain x86_64 image, `qnx/evidence/x86_64/nopolicy/`):

| check | result |
|---|---|
| root AI: 11 attacks × 200 | **10 of 11 attacks get through** (200 / 200 each; the type switch is n/a without a policy) |
| uid 1000 AI: 11 attacks × 200 | refused by file modes (EACCES) and Takt's euid checks (EPERM); type switch n/a |
| root-AI fault batch (`-K -r`, 200 trials, 153 injected faults) | **197 / 200 trials fail, 86 with unsafe outcomes** |

**Found and fixed along the way:**
1. **Root signals root (policy v1).** A root `takt_ai_t` could `kill(pid, 0)` takt-mgr in 200 / 200 tries, because
   both were uid 0. Fixed by the uid switch (`-U 610`/`-U 611`). In v2 the probe is refused 200 / 200.
2. **Inherited connections bypass `channel_connect`.** The kernel checks it when a connection to a server is first
   made.
   - In v1, the harness's root AI child inherited the harness's open files on `/data`. Its first trace-tamper attempt
     in each cell succeeded, and **589 / 600** trials then failed the trace oracle. The 6 policy attacks were still
     refused in every trial.
   - Isolated cleanly: the same root AI was refused 5 / 5 with stdout on the ssh pipe, and allowed 5 / 5 with stdout
     on `/data`.
   - Fix: in `-S` mode the harness's AI child closes every inherited descriptor and takes its type afresh. The rule
     for deployment is documented in SECPOL.md. The matrix keeps a row that shows the effect.
   - **Not fixed:** making the trace independent of how the AI is started needs a dedicated trace server. That is
     future work.

## 2b. Codelab

[`docs/codelab.md`](../docs/codelab.md) covers 10 steps: build with `qcc`, build an image, boot it in QEMU, start
Takt, catch a lying checker, verify the record, replay it in the browser, try to tamper as uid 1000, and clean up.
Each step has **Must hold** lines.

**Run from an empty folder:** fresh clone, fresh `qcc` build, fresh `mkqnximage` image, QEMU on the host.
- **Every Must hold matched.** The replayed trace's sha256 (`96fb2a5d4e0f`) equals the repository's recorded demo
  trace, byte for byte, because the trace has no timestamps.
- **The first run found three problems, all fixed in the text:**
  - `on: Permission denied` in step 8: uid 1000 cannot enter root's home, so the lab moved to a root-owned 755
    folder;
  - step 5's `grep` also matched history lines;
  - `mkqnximage` refused a `vm` folder holding a log file.
- **Not done:** an outside reader following it, as qnx-blueprint did. Step 9 (the secure image) is a pointer to
  SECPOL.md, not a tested walkthrough.

## 2c. Fixes and quality work

| what | count / result |
|---|---|
| **Trace verifier accepted text after the hash.** Found by the new fuzzer: a field appended after the hash isn't covered by it, and JSON keeps the last duplicate key, so a forged `"outcome":"done"` would be read | fixed in all three verifiers (C, Python, replay page JS); regression tests in `test_trace` and `test_trace_verify.py`; fuzzer then **0 findings in 1,000,000 inputs** under ASan + UBSan |
| host build of the portable core (`qnx/host.mk`): strict warnings (`-Wconversion -Wshadow …`), ASan + UBSan, fuzzer | 3 warnings fixed; `test_core` 43/43, `test_trace` 9/9 under sanitizers |
| CPU-load test helper spun forever at priority 15 on a pipe read error (seen under the policy) | exits on error now |
| `takt-ctl release` printed job 0 (the reply overwrote the request) | fixed |
| an unknown command on the control node returns ENOTTY, not ENOSYS | test corrected |
| new tests | test_integration 20 → 25 (control node: operator set and trace record, bad values rejected, busy during a job, unprivileged refused; full attack set refused); test_trace 8 → 9; total **97 → 103** per guest |

## Not done / open

- ~~x86_64 secure image~~ **done on 2026-12-08:** suite 103/103; typed AI refused 2,200/2,200 as uid 1000 and as
  root; secured fault runs 600/600 + 600/600, 0 unsafe (`qnx/evidence/x86_64/secpol/`).
- ~~The original campaign guests~~ **done on 2026-12-08:** after the campaign, the new build passed 103/103 on both.
- **Trace server:** a dedicated resource manager for the trace, so the kernel protects it even from an AI that
  inherited a filesystem connection.
