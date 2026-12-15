# Learnings from six open QNX hackathon repos

Studied on 2026-12-07 from read-only shallow clones (outside this repo). **No code was copied**: this file records
patterns and ideas, in our own words. Where Takt adopts an idea, the Takt code is written from scratch against the
QNX SDP 8.0 documentation.

| repo | what it is | licence (from its LICENSE file) |
|---|---|---|
| DmitriyTopka/qnx-blueprint | checks a QNX system's message traffic against a YAML "contract" in CI, and turns that contract into a secpol policy the kernel enforces | Apache-2.0 |
| Mariana-Codebase/qsplintnx | a filter daemon in front of a closed driver that refuses known exploit messages; secpol keeps clients from bypassing it | Apache-2.0 (+ NOTICE; vendored ed25519 reference code under its own terms) |
| AdamBabinicz/qnx-pulse-studio | a determinism workbench: an on-target agent (`/dev/qnxpulse`), a web cockpit, guided experiments and a codelab | MIT |
| gavin-rose/elixir-qnx | Erlang/OTP + Elixir + Phoenix cross-compiled for QNX 8.0 in a Docker toolchain | MIT |
| zlhk100/vcockpit | composes QNX and Linux guest displays into one cockpit through QEMU dma-buf and a Wayland compositor | code GPL-2.0-or-later, docs CC-BY-4.0 (SPDX per file) |
| ethanrossauto/qnx-air-quality-sensor | an I²C air-quality sensor published as COVESA VSS signals through the QNX signal service and Sensor Framework | MIT |

vcockpit is GPL-2.0-or-later. Nothing from it may enter Takt (Apache-2.0) even in paraphrased code form; only the
general idea of a static-storage check is noted below.

## 1. Resource manager and secpol patterns

**qsplintnx: a separate, typed control channel.**
- The daemon attaches its public device paths on one channel and its control node on a second channel created
  with its own dispatch.
- In the policy, `allow_attach <daemon type> <path> <channel type>` gives each channel its own type. A
  `channel connect` rule then lets only the control tool's type reach the control channel.
- The kernel therefore refuses a client's connection to the control node before the daemon sees any message, and
  it refuses it whatever the client's uid.
- Its policy comments explain, rule by rule, which bypass each rule closes ("ONLY splintd may connect to the
  driver's channel"). Its policy generator refuses to emit a policy whose base rules would reopen a bypass.

**qnx-blueprint: learn, then check, then go secure.**
- Workflow: `mkqnximage --secpol=develop` → start every process with `on -T <type>` → exercise everything the
  finished system must do (ssh logins, scp, pidin, slay) → read `/dev/secpolgenerate/policy` → check the learned
  policy against the design → rebuild with `--secpol=secure`.
- Practical warnings it found the hard way:
  - Don't run `tracelogger` while learning: secpolgenerate loses the events.
  - On x86_64, `sshd_t` needed `setuid:0` and `setgid:0` in secure mode.
  - Keep `format=vmdk` and the virtio-rng device on aarch64 QEMU.
- It proves which policy the kernel loaded by comparing the md5 of the `secpolcompile` output on the host with
  `md5sum /proc/boot/secpol.bin` on the target.
- In develop mode, `type X restricted` in `/data/var/secpol/config` holds a single type to the policy while the rest
  of the system keeps learning. That is a cheap first step before a fully secure image.

**Both** use `secpol_resmgr_attach()`, which behaves exactly like `resmgr_attach()` when there is no policy. The
same binary therefore runs on a policy-less image and a secure image, and mount-point ownership can come from the
policy.

**qnx-pulse-studio:**
- per-open OCBs (`iofunc_ocb_calloc`) for re-entrant reads;
- a versioned binary devctl ABI ("ABI v1") alongside a text interface for the shell;
- `MsgSendPulse` / `SIGEV_PULSE` and explicit `pthread_setschedparam` for its real-time experiments.

**Takt today** (for comparison):
- one channel and one thread;
- `iofunc_client_info_ext` for euid checks;
- `procmgr_ability` deny-and-lock after start-up;
- no secpol at all.

## 2. Coding patterns worth adopting

- **Warnings as a contract** (vcockpit, qsplintnx): `-Wall -Wextra -Werror` plus `-Wconversion -Wshadow
  -Wstrict-prototypes -Wmissing-prototypes -Wformat=2` on host builds of the portable core. Takt's core is plain
  C11 and can take the strict set on the host.
- **Sanitizers on the portable core** (qsplintnx CI): the same unit tests built with clang ASan + UBSan, plus a
  small fuzzer over the parser. Takt's equivalents are `takt_core.c` (state machine) and `takt_trace.c` (JSON
  field parsing and hash chain).
- **Cite the API doc for every non-obvious call** (qsplintnx header comments name the SDP doc page). Takt should
  cite the doc pages for the secpol calls.
- **Mark unverified assumptions in code** (qsplintnx `VERIFY-ON-TARGET`): honest, and greppable before a release.
- **Record deviations from your own coding rules** (vcockpit `DEVIATIONS.md` and a mutable-static allowlist). This
  is too heavy for a hackathon, but the idea of an explicit list is good.

## 3. Testing and CI

- **Split CI honestly** (qsplintnx, blueprint):
  - GitHub runners build and test only what needs no QNX SDP: the portable core, the tools and the docs.
  - On-target runs happen on a machine with the SDP, and their transcripts are committed as evidence.
  - The CI file says this in a comment.
- **Tests over recorded evidence** (blueprint `test_kernel_denied.py`): kernel traces captured on secure images are
  checked into `tests/data/`, and unit tests assert on them, e.g. "the backdoor was refused by the kernel on both
  architectures". The claim is then re-checked on every commit without QNX.
- **Evidence audits** (pulse-studio `evidence_audit.py`): a zero-dependency script checks that the numbers in
  EVIDENCE.md match the raw samples. Takt's replay generator already re-verifies the chain before it publishes; the
  results docs should get the same treatment.
- **Gate scripts with exit codes** (pulse-studio SLA gate: 0 for PASS, 1 for FAIL, checked in CI on both a pass and
  a fail input). Takt's `trace_verify.py` already exits non-zero; CI should prove both directions.

## 4. Codelab structure

- **blueprint** (best of the six):
  - Header metadata (id, duration per step, difficulty).
  - A `$LAB` folder set once per shell.
  - Each step says **what must hold**, not just what to type ("the order of the three can differ; the set must
    not").
  - Long outputs are cut to the lines that matter.
  - Apple-Silicon differences are stated once, up front.
  - Then a **second reader** (an AI agent with no access to the author's notes) followed it word for word from an
    empty folder. The deviations are tabulated, and every problem is fixed and listed.
- **pulse-studio**: numbered steps, two terminals named explicitly (target shell vs host), a completion checklist,
  and a troubleshooting section.

## 5. How they prove claims

- **Kernel refusals shown verbatim** (blueprint, qsplintnx): `Operation not permitted` from the real program, plus
  the same refusal found in a kernel trace.
- **Policy identity**: md5 of the compiled policy = md5 of `/proc/boot/secpol.bin`.
- **Negative controls**:
  - blueprint shows the backdoor *succeeding* while learning, then refused when secure;
  - qsplintnx shows the exploit crashing the driver unpatched, then refused with the rule loaded.
- **Re-runnable from scratch**, with the outsider's run report committed.
- **Scope stated precisely**:
  - blueprint says what its check does *not* flag (routes from processes outside the contract);
  - elixir-qnx credits the prior proof of concept it builds on and states the gap it fills.
- **Credentials handled visibly** (elixir-qnx): passed as Docker build secrets and never written into an image
  layer.

## 6. What to adapt for Takt

1. **A secpol policy for Takt** (priority a). Kernel-enforced roles, so a compromised or lying AI process is refused
   by the kernel, not only by Takt's own checks:
   - `takt-mgr` serves its control node (thresholds, checker selection) on a **separate channel of its own type**.
     Only the operator tool's type may connect to it. The AI's type may connect only to the supervisor's data
     channel and the bridge.
   - Only `plc_sim_t` may attach the PLC path; only the supervisor and the world may connect to the PLC.
   - The AI's type gets no channel to the filesystem that holds the trace and no `pathspace` (so it can't attach a
     fake `/dev/takt`). This holds **even if the AI runs as root**: that is the new claim, shown with a root-AI
     negative control.
   - Use `secpol_resmgr_attach()` so the same binaries run with and without a policy.
2. **Learn → edit → secure**, following blueprint's order. Keep the learned base and the hand-written Takt rules in
   separate files, with each Takt rule commented by the bypass it closes (as qsplintnx does).
3. **Prove the loaded policy**: md5 of the compiled policy on the host = `md5sum /proc/boot/secpol.bin` on the guest.
4. **Count kernel refusals by errno**: EPERM from secpol vs EACCES from file modes. Pass/fail counts only.
5. **Codelab with a must-hold line per step**, run end to end from a clean folder, with a run report.
6. **Host CI for the portable core**: strict warnings, plus ASan/UBSan on `test_core` and `test_trace`, and a
   short fuzz pass over `takt_trace_get_s/get_u/verify_line`.

## 7. What to avoid

- **Shipping a learned policy unreviewed.** blueprint shows one bad run poisoning the policy for good. Every Takt
  rule is hand-written; the learned part covers only the base system (sshd, filesystems, shell).
- **Overclaiming the enforcement point.** A refusal the resource manager makes after reading the client's
  credentials is a Takt check. A refused `ConnectAttach` is a kernel check. Label which is which.
- **Timing claims.** pulse-studio's centrepiece is latency and determinism numbers. Takt's licence rule forbids
  publishing QNX timing or OS comparisons, so we show none.
- **Copying GPL code** (vcockpit) into an Apache-2.0 repo, or vendored third-party code without its notice.
- **Unpinned "it works on my machine" setup.** elixir-qnx pins its toolchain in Docker. Takt's host setup lives
  outside the repo.

## 8. Found while applying this to Takt (our own runs, 2026-12-07)

Not from the six repos: what we hit building the Takt policy ([`qnx/SECPOL.md`](../qnx/SECPOL.md)).

- **`mkqnximage` needs `LC_ALL=C` for policy images.** It joins start-up snippets with a shell glob. Under a UTF-8
  locale `~30` (start all services) sorts before `50` (load the policy). The services then start without a policy,
  devb never comes up, and `/boot`, `/system` and `/data` fail to mount with `Invalid argument`. Plain images boot
  either way, which hides it. A clean rebuild (`rm -rf output`) is needed after changing the locale.
- **Don't declare base-system types in a develop-mode initial policy.** Declaring `slogger_t` etc. in the
  `--policy` given to a develop image made `on -T slogger_t` fail with `Security type invalid`, and the image no
  longer booted. Learn with `--policy=none`, and add hand rules only to the final secure policy.
- **Types named in a develop-mode initial policy are enforced.** secpolgenerate learns the rest. That is a cheap way
  to test a few types before going fully secure, and its `errors` file names every refusal.
- **secpolgenerate auto-derives `<type>__run` types** and makes `secpol_transition_type(NULL, NULL, 0)` succeed even
  without a derive rule. The learned policy then contains `derive_type takt_mgr_t run takt_mgr_t__run`. Our join
  script drops these in favour of the hand-written names.
- **Strip, don't trust, what the shell learned.** The ssh shell that ran our tests learned `channel_connect` to the
  PLC and `takt:release`. Shipped as is, any root login would have been an operator. `make_policy.py` strips such
  powers from base types and lists each one in the output header.
- **`sync` before stopping a guest.** A policy file copied into `/data` and followed by a hard QEMU kill was lost
  (qnx6, `commit=low`).
- **Two channel types from one process need both relabelled.** `secpolcompile` refuses to relabel only the control
  path (`channel for type ... cannot be relabeled`), because both channels start with the creator's type.
- **An unknown devctl on a resource manager comes back as `ENOTTY`**, not the `ENOSYS` the handler returned.
- **Root still signals root.** In a secure image a root process of a restricted type could still `kill(pid, 0)`
  takt-mgr, because both were uid 0 and signalling the same uid needs no ability. The fix is to run the supervisor
  and the PLC as their own uids after set-up.
- **A fuzzer earned its keep on day one.** The trace verifier accepted text after the hash, and a JSON parser keeps
  the *last* duplicate key, so an appended `"outcome":"done"` would have been read as the outcome. All three
  verifiers now require the hash to be the last field.
- **`channel_connect` is checked when a connection is first made, not on every open.** A restricted type that
  already holds a connection to a server, even one inherited through an open file, can open other paths on that
  server. Measured on our secure image: a root `takt_ai_t` was refused truncating the trace 5 of 5 times with
  stdout on the ssh pipe, and allowed 5 of 5 times with stdout redirected to a file on the same filesystem.
  Spawn restricted processes with no descriptors open on servers they must not reach.
- **QEMU grows a monolithicFlat vmdk descriptor on every open.** It appends a `parentCID=` line to the 512-byte file;
  after a dozen restarts the extent line fell off and QEMU refused the disk (`no extent lines present`). The raw disk
  was intact. `run-vm.sh` now rewrites the descriptor before every boot.
- **The guest freezes were the disk driver.** In three captures, `devb-virtio`/`devb-eide` worker threads deadlocked
  on a mutex chain and everything touching the disk blocked (`pidin` typed into the serial console through a QEMU
  chardev socket; vCPUs idle in `cpu_halt`). The lesson for Takt: keep the safety path off the filesystem (trace
  writer thread).

