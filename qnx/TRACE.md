# The Takt trace: the eval record, written by QNX

Takt is the eval layer for learned robots. A score is only worth something if the system being scored can't
edit it. So the score isn't kept by the AI: **`takt-mgr` writes it, on QNX, one record per supervisor step**,
from its own decisions, into a file the AI process can read but can't change.

## Format: append-only JSON Lines, hash-chained, no timestamps
Every record is one line with a fixed key order:
```json
{"seq":12,"cell":"/dev/takt0","job":5,"step":3,"seg":1,"event":"check","verdict":"RECOVERABLE","score_milli":500,
 "action":"rollback","to":0,"reason":"recoverable","state":"RECOVER","outcome":"",
 "prev":"<sha256 of the previous record>","hash":"<sha256 of this record up to ,\"hash\":>"}
```

| field | meaning |
|---|---|
| `seq` | position in this cell's trace (0, 1, 2, …), continued across takt-mgr restarts |
| `cell`, `job`, `step` | which supervisor, which job, step id within the job (0 = its BEGIN) |
| `seg` | the segment the step is about |
| `event` | `begin`, `check` (checker ran on a feature window), `result` (verdict supplied), `watchdog`, `budget`, `release`, `outcome` |
| `verdict`, `score_milli` | the checker verdict and score (×1000) for check / result steps |
| `action` | what the supervisor did: `run`, `commit`, `rollback` (with `to` = target segment), `hold_safe`, `done`, `release` |
| `reason` | why (`worked`, `recoverable`, `unrecoverable`, `retries_exhausted`, `watchdog`, `budget`, `interlock`, …) |
| `state` | supervisor state after the step |
| `outcome` | only on `event:"outcome"` records: the job's result, `done`, `hold_safe` or `aborted` (operator release of a running job). Exactly one per job |
| `prev`, `hash` | the chain. The first record of a file chains from 64 zeros |

There are no timestamps: the trace is an eval record of decisions, not a timing log.

## Guarantees and how they're enforced
| property | mechanism |
|---|---|
| The AI can't write, truncate, delete, rename or plant records | takt-mgr opens the file `O_APPEND` before dropping its procmgr abilities. The file is `0644` and the directory `0755`, both owned by root; the AI runs as an unprivileged uid |
| Records come from the supervisor, not the AI | every record is produced inside takt-mgr's message handler or watchdog from its own state machine. The AI only sends commands, which are validated. A rejected command changes nothing and produces no record |
| Edits, deletions and reordering are detectable | SHA-256 hash chain. `takt-trace-verify` (C, on target) and `scripts/trace_verify.py` (Python, off target) are independent implementations |
| A truncated / suppressed tail is detectable | takt-mgr publishes the current head hash and record count in `cat /dev/takt` (`trace=… records=… head=…`); a verifier compares the file's last hash with it |
| The outcome is the true one | with the interlock (`-I`), a commit needs the cell's own goal sensor to agree, so a `done` outcome can't come from a lying checker. The fault campaign checks every trial's outcome record against the physical truth (qnx/FAULTS.md) |

## Two more things in the record (added 2026-12-07/08)

- **`config` records.** Every accepted change of the checker or its thresholds (through `/dev/taktN/ctl`, operator
  only) is one chained record, part of no job:
  - `event` and `action` are `"config"`;
  - `score_milli` = worked threshold × 1000, `to` = recoverable threshold × 1000, `reason` = the checker's name.
  - `takt-trace-verify` counts them (`config=N`); `trace_verify.py` keeps them out of the per-job rows.
- **The served copy.** takt-mgr keeps every record in memory, up to 64 MiB, and serves it **read-only** at
  `/dev/taktN/trace`. It refuses any write-open (EROFS), root included. Under the Takt security policy that node
  sits on the control channel, which only operator types may connect to.
  - A process that can damage the trace *file* (a root AI that inherited a filesystem connection) cannot change
    this copy.
  - Verify it like a file: `takt-trace-verify /dev/takt/trace -c /dev/takt`. Diff it against the file to expose an
    edit. See `SECPOL.md` and `evidence/*/secpol/v5/`.
- **The file is written by a separate thread.** The decision path only appends to the in-memory copy, and a writer
  thread puts it in the file. If the filesystem freezes, commands, the watchdog and the served copy keep working;
  measured with a test resource manager whose writes never return (`guest.sh frozen_disk`): the final build passes
  3/3, while the old synchronous build hangs on 3/3. The file may trail the published head by a moment, so readers
  wait for it (harness, tests). Beyond the 64 MiB copy, records are written synchronously.
- **Format hardening.** All verifiers (C, Python, the replay page) reject a line with anything after the hash. A
  fuzzer found that an appended field (e.g. a second `"outcome"`, which a JSON parser would read instead of the
  first) was not covered by the hash.

## Using it as an eval set
```sh
# on the target
takt-trace-verify /data/takt/takt.jsonl -c /dev/takt      # chain + head check, outcome and step counts
# off target, across a fleet
python3 qnx/scripts/trace_verify.py cell*.jsonl --jobs evalset.jsonl
```
`--jobs` writes one row per job: `cell, job, outcome, reason, steps, commits, rollbacks, verdicts`. That gives a
policy's outcome distribution (done / hold_safe / aborted), rollback counts and checker verdict mix,
computed from records the policy couldn't influence except by its actual behaviour.

## Tests
- `test_trace` (unit, on the guests): SHA-256 against the FIPS 180-4 vectors (including the million-`a`
  message); record format; chain verify; detection of an edited, deleted, reordered or malformed record;
  append and resume across a restart.
- `test_integration` (live takt-mgr):
  - a rollback job is recorded step by step with the right verdicts, actions and rollback targets;
  - a watchdog hold and an operator abort produce the right outcome records;
  - the whole file verifies, and its end matches takt-mgr's published head;
  - a uid-1000 process can't append, truncate, unlink, rename or plant files, but can read.
- `scripts/trace_verify.py` (Python, independent implementation) verifies traces written on the guest, and
  detects an edited outcome, a deleted or reordered record, and a truncated tail (with the published head):
  `qnx/scripts/test_trace_verify.py`.
- The fault campaign: every trial's outcome record and commit count are checked against plc-sim's
  independent counts and the world's truth. The AI process tries to tamper in every lying, crash and garbage
  trial. Any mismatch or successful tamper fails the trial.
