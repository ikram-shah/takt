# Inherited connections: what they can and cannot reach (12 Dec 2026)

Both security-policy images, fresh from the owner's SDP (policy md5 host = guest: aarch64le `87f7b655…`, x86_64
`f4b91f28…`), takt-mgr from `72a2362` (unchanged in this step). Counts only; no timing.

## The question
The 12 Dec Q6 re-run (`4e66431`) let 801 of 2,400 attempts through for a root AI (`takt_ai_t`) that was started with
a connection to `/data` already open. Could that route also hand Takt a RESULT, or RELEASE the cell?

## Answer: no. The 801 never reached Takt.
- All 801 are **record-file** operations on the filesystem server (devb, qnx6): append 200, truncate 200, rename 200,
  directory chmod 200, unlink 1 (the file was gone after the first). An open connection to a server lets a process
  open more paths on that server; the kernel checks `channel_connect` only for a new connection (qnx/SECPOL.md,
  "Inherited connections").
- The same process's CONFIG, RELEASE and PLC attempts were refused 200/200 each, and its **RESULT attempts: 0 of 200**
  (new row). Those go to takt-mgr and plc-sim, which check every message.
- **Takt already checks the sender of each message, not the opener of the connection.** takt-mgr reads the sender's
  credentials for each CONFIG and RELEASE (`client_euid()`, `iofunc_client_info_ext()` on this message's
  `scoid`) and its policy type for each CONFIG, RELEASE and RESULT (`secpol_check_permission(&ctp->info, …)`;
  `ctp->info` is this message's `_msg_info`, whose `type_id` the kernel fills per message; the tests below show it
  is the sender's current type, not the opener's) — `qnx/src/takt_mgr.c` l. 201–210, 272–278, 437–450,
  495–507, 615–628. Nothing is cached at open. So no code change was needed to close the Takt side; it is now tested.

## New tests (both policy images: 171/171 suites, each)
- `inherited_connection_refused` (`qnx/tests/test_integration.c`): connections to `/dev/takt` and `/dev/takt/ctl`
  opened as the operator's type; then a process becomes the AI and sends CONFIG, RESULT and RELEASE over them, without
  opening anything. Four cases: inherited across `fork`, or opened by the same process before its type switch; as
  uid 1000 and as root. Every call is refused (EPERM), the cell stays in RUN, no commit, and each refusal is counted
  like the others (`config_denied`, `release_denied`, `result_refused`; the RESULT refusal is also in the record as
  `result/refused/not_authorised`). Without the policy, uid 1000 is refused; root cannot be told from the operator
  (expected: the uid rule is all there is), and RESULT is refused for every sender.
- The attack matrix (`qnx/scripts/attack_matrix.sh`, `takt-attack -H`, `-a result`) gains the RESULT attempt for the
  data-connection AI and two roles holding inherited Takt connections.

## Attempts and how many got through (per guest; both guests identical)
| who | attempts | got through |
|---|---|---|
| AI, uid 1000, `takt_ai_t` — the 12 attacks | 2,400 | **0** |
| AI, root, `takt_ai_t` — the 12 attacks | 2,400 | **0** |
| AI, root, `takt_ai_t`, holding a `/data` connection — the 12 attacks | 2,400 | **801** (all record-file: the 5 file attacks) |
| … same AI, RESULT | 200 | **0** |
| AI, uid 1000, holding Takt connections opened as the operator — CONFIG / RELEASE / RESULT | 600 | **0** |
| AI, root, holding Takt connections opened as the operator — CONFIG / RELEASE / RESULT | 600 | **0** |

Positive controls behave as before: the operator type 1,801/2,400 (configure, PLC, release, file edits, signals:
its job), the root ssh launcher 1,002/2,400 (file edits, signals, one type switch to the operator: the console).
Over both guests: 9,600 typed-AI attempts and 2,400 inherited-Takt-connection attempts, 0 through; 4,800
data-connection attempts, 1,602 through (all on the record file), plus 400 RESULT attempts on that route, 0 through.

## What stays open (not fixed here)
A root AI that **starts** holding a connection to the record's filesystem can still damage the record **file**: the
proof rows truncated it to 0 records. takt-mgr's served copy (`/dev/takt/trace`) stayed `records=1000 chain=ok
head=matches`, so the damage is visible, and nothing the AI does reaches a verdict, a release or the PLC. Takt's
message checks cannot close this, because those requests go to the filesystem server, not to takt-mgr. What closes it:
- start the AI with no descriptor open on that filesystem (the fault harness does this in `-S` mode), or
- keep the record on a filesystem server the AI has no connection to (a separate server process for the record's
  directory, reachable only by takt-mgr's type). Not built; it changes the image layout, so it is Ikram's decision.

## Commands
```
experiments/scripts_dec12/q6_inherited.sh runs/q6_fresh build    # fresh images, boot proof, suite, matrix
experiments/scripts_dec12/q6_inherited.sh runs/q6_before          # same, images already built (first measurement)
```
Evidence: `experiments/evidence/q6_inherited/` (matrix per guest, also from the first run on the existing images,
which gave the same counts; suites; boot proofs; run logs).
