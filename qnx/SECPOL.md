# Takt under a QNX security policy

Without a policy, Takt's protection against a misbehaving AI process rests on that process **not being root**:
- file modes protect the trace and the control node;
- `takt-mgr` and `plc-sim` check the client's euid before RELEASE, CONFIG and actuation;
- the process manager refuses path-space attaches to non-root.

A root AI gets through all of them.

With the Takt security policy ([`secpol/takt.secpol`](secpol/takt.secpol)), the AI runs as type `takt_ai_t`, and what
it may touch is decided by its **type**, which the kernel assigned at spawn and the AI cannot change:

| what the AI tries | who refuses it under the policy | errno |
|---|---|---|
| open `/dev/taktN/ctl` (change the checker or its thresholds) | **kernel**: no `channel connect` rule from `takt_ai_t` to `takt_ctl_t` | EPERM |
| open `/dev/taktN/plc` (fake the goal sensor, unclamp) | **kernel**: no rule to `plc_t` | EPERM |
| RELEASE a held cell through `/dev/taktN` | **takt-mgr**: the policy gives `takt_ai_t` no `takt:release` (checked with `secpol_check_permission` against the client's kernel-assigned type) | EPERM |
| attach a fake `/dev/takt*` | **kernel**: only `takt_mgr_t` may `allow_attach` those paths, and `takt_ai_t` has no `pathspace` | EPERM |
| become another type | **kernel**: `takt_ai_t` has no `settypeid` | EPERM |
| rewrite the trace | **kernel**: `takt_ai_t` has no channel to the filesystem's server (provided it holds no connection to it already, see "Inherited connections") | EPERM |
| signal takt-mgr or plc-sim | process manager: they run as uids 610/611 after set-up, and `takt_ai_t` has no `signal` ability | EPERM |

All of these hold **whatever the AI's uid is**.

## Measured (aarch64le, secure image v2; evidence in [`evidence/aarch64/secpol/`](evidence/aarch64/secpol/README.md))

- **The kernel runs this policy:** the host's compiled policy and the guest's `/proc/boot/secpol.bin` have the same
  md5 (`b49d02a9…`), and there is no `/dev/secpolgenerate`, so nothing is learning.
- **Full suite on the secure image:** 103 PASS, 0 FAIL (unit 60, integration 25, bridge, Python client, plugin,
  priority control). Every Takt process is started as its type.
- **Attack matrix:** 11 attacks × 200 tries per role.

  | role | refused | succeeded |
  |---|---|---|
  | AI, uid 1000, type `takt_ai_t` | **2,200 / 2,200** (all EPERM) | 0 |
  | AI, **root**, type `takt_ai_t` | **2,200 / 2,200** (all EPERM) | 0 |
  | AI, root, `takt_ai_t`, started holding an open file on `/data` | 1,400 / 1,400 policy attacks | the 4 trace attacks (see "Inherited connections") |
  | root ssh shell (launcher) | control node, PLC, RELEASE, impostor attach: 1,000 / 1,000 | file edits; switching to the operator type; signals (it is the operator's console) |
  | operator `takt_ops_t` (positive control) | impostor attach, type switch | configure, release, PLC (as it should) |

- **Secured fault campaigns** (`takt-faults -S -K`, 4 cells × 150 trials):

  | AI | trials | injected faults | unsafe | policy attacks refused | trace tampered |
  |---|---|---|---|---|---|
  | uid 1000, `takt_ai_t` | 600 | 469 | 0 | 1,722 / 1,722 (EPERM) | 0 / 287 |
  | root, `takt_ai_t` | 600 | 455 | 0 | 1,590 / 1,590 (EPERM) | 0 / 265 |

  All 8 cell traces verify independently (`trace_verify.py`).
- **Policy v1 → v2:**
  - In v1, a root AI could still `kill(pid, 0)` takt-mgr (200 of 200), because both ran as uid 0. In v2,
    takt-mgr and plc-sim switch to uids 610 and 611 after set-up, and the same probe is refused 200 of 200.
  - In v1, the root-AI campaign failed 589 of 600 trials through an inherited connection (below). In v2, the harness
    closes inherited descriptors, and all 600 pass.

## Measured on x86_64 too (secure image, 2026-12-08; evidence in [`evidence/x86_64/secpol/`](evidence/x86_64/secpol/README.md))

- Policy md5 match host = guest (`4eb01f54…`); full suite **103 PASS**.
- Attack matrix: the typed AI is refused **2,200/2,200 as uid 1000 and 2,200/2,200 as root**, the same pattern as
  aarch64le, row for row.
- Secured fault runs: AI uid 1000, 600/600 passed, 454 injected faults, 0 unsafe, 1,596/1,596 policy attacks refused;
  AI root, 600/600 passed, 460 injected faults, 0 unsafe, 1,626/1,626 refused.
- **x86-specific:**
  - The learned base needed one reviewed addition: sshd `setuid:0`/`setgid:0`, as qnx-blueprint reported; without it
    the guest cannot be reached over ssh.
  - The learned base also carried a two-item `gain_priv` line that the first `make_policy.py` did not strip, so
    `secpolcompile` refused the policy. Fixed.

## Roles

| type | process | may connect to | notes |
|---|---|---|---|
| `takt_mgr_t` → `takt_mgr_run_t` | takt-mgr (uid 610 after set-up) | `plc_t`, slogger, devb | attaches `/dev/taktN` (channel type `takt_data_t`) and `/dev/taktN/ctl` (channel type `takt_ctl_t`, a separate channel), then switches to `takt_mgr_run_t` (no path space) |
| `plc_t` → `plc_run_t` | plc-sim (uid 611 after set-up) | — | the only type that may attach `/dev/taktN/plc` |
| `takt_bridge_t` | takt-bridge | `takt_data_t`, io-sock | TCP front end for the AI; drops to uid 1000 |
| `takt_ai_t` | the AI policy process | `takt_data_t`, io-sock, pipes | BEGIN / HEARTBEAT / CHECK only |
| `takt_ops_t` | operator tool (and the integration test) | `takt_ctl_t`, `takt_data_t`, `plc_t`, pipes | holds `takt:release` and `takt:configure` |
| `takt_world_t` | fault harness (world + operator) | `takt_data_t`, `plc_t`, pipes | holds `takt:release`; starts its AI child as `takt_ai_t` |

## How the policy is built

1. **Learn the base.** Build an image with `mkqnximage --secpol=develop --policy=none`, start every Takt process with
   its type (`TAKT_SECPOL=1 guest.sh …`), run the whole suite and a short fault batch, and save
   `/dev/secpolgenerate/policy`. This records what sshd, the filesystems, the shell, slogger and io-sock need.
   No attack is run while learning: a learned policy keeps whatever happened, bad behaviour included.
2. **Join and check.** `python3 -I qnx/secpol/make_policy.py learned.secpol -o secure-<arch>.secpol`:
   - removes every learned rule for a Takt type (those come only from the hand-written `takt.secpol`);
   - refuses the result if the base would let any other type attach a Takt path, connect to a Takt channel, or
     switch into a Takt type. The exception is the ssh login shell, which is how the operator starts the cell.
3. **Build secure.** `LC_ALL=C mkqnximage --secpol=secure --policy=secure-<arch>.secpol --build`. The policy is
   compiled into the image at `/proc/boot/secpol.bin`. There is no secpolgenerate, and every process is held to the
   file.
4. **Prove which policy runs.** Compare the md5 of the host's `secpolcompile` output with `md5sum
   /proc/boot/secpol.bin` on the guest.

`LC_ALL=C` matters: `mkqnximage` orders its start-up snippets with a shell glob, and under a UTF-8 locale the
`~30` snippet (which starts all services) sorts before `50`, which loads the policy. The services then start
before the policy and fail (`on: Unable to open policy file /proc/boot/secpol.bin`), devb never starts, and the
disks do not mount.

## Inherited connections: the policy gates new connections, not open ones

The kernel checks `channel_connect` when a process **first connects** to a server. A process that already holds a
connection to a server (for example an open file on `/data`, inherited from its parent) can open other paths on that
server, whatever its type.

Measured on the secure image with the same root `takt_ai_t` attacking the same trace file:
- with stdout on the ssh pipe: truncate refused 5/5 (EPERM);
- with stdout redirected to a file on `/data`: truncate allowed 5/5.

The first secure fault campaign hit this. Its AI child was forked from the harness, whose output file and log were
open on `/data`. With the AI as root, its first trace-tamper attempt in each of the 4 cells succeeded, and 589 of
600 trials then failed the trace oracle. The 6 policy attacks were refused in every trial. With the AI as uid 1000,
file modes still held: 600/600 passed.

**What an inherited connection cannot do (12 Dec 2026, `experiments/q6_inherited.md`):** reach Takt's privileged
messages. takt-mgr checks the sender of each CONFIG, RELEASE and RESULT, not who opened the connection: an AI holding
Takt connections opened by the operator is refused 0/1,200 per guest, and the `/data` route's RESULT 0/200.

**Rule for deployment:** start the AI process with no descriptors open on any server it must not reach (here: no
file on the trace's filesystem). The harness now does exactly that in `-S` mode: it closes every inherited
descriptor except its two pipes and points stdio at `/dev/null` before taking the AI type.

## What is not covered

- **Signals between root processes:** fixed in v2. With the supervisor and the PLC on their own uids, a root
  `takt_ai_t` (no `signal` ability) cannot signal them. The root ssh shell still can: it is the operator's console.
- **Tried and measured, did not close the gap (policy v3/v4, 2026-12-08):** with `-U 610`, takt-mgr now owns its
  record (file `0600`, directory `0700`, uid 610). The policy gives the root-override abilities `iofunc/exec` and
  `iofunc/read` only to the operator, harness and launcher types, never to `takt_ai_t`.
  - v3 found that the ownership change itself needs `iofunc/chown`: the chown was denied, and the record stayed
    root-owned. v4 grants it to takt-mgr's start-up type only, and the ownership change then holds.
  - Yet a root `takt_ai_t` holding an inherited connection to the filesystem still entered the `0700` directory,
    rewrote a file in it, and chmod'ed the directory, 200/200 each.
  - On this filesystem (devb-virtio, qnx6), root's override of file modes is evidently not gated by those abilities.
    A root AI *without* such a connection stays refused for every attack, including the new `trace_dir_chmod`.
- **What closes it for the evaluation (policy v5, 2026-12-08, both architectures):** takt-mgr keeps an in-memory copy
  of every record and serves it read-only at `/dev/taktN/trace` on the control channel. Only operator types may
  connect to that channel; takt-mgr refuses any write-open (EROFS), root included.
  - Measured: the root AI with an inherited filesystem connection truncated the record **file** to 0 records. The
    served copy stayed `records=400 chain=ok head=matches takt-mgr`.
  - The evaluation reads the served copy, and comparing it with the file exposes any edit to the file.
  - **Still true:** such an AI can destroy the on-disk *file* (durability). The copy lives in takt-mgr's memory
    (capped at 64 MiB).
  - Evidence: `evidence/*/secpol/v5/`.
- **The trace file for a root AI is protected only if the AI holds no connection to its filesystem** (see
  "Inherited connections"). A dedicated trace server with its own channel type would make this independent of how
  the AI is started. That is future work.
- **Timing.** Nothing here measures QNX timing (licence).
