# Takt threat model

Status: draft of 9 Dec 2026, updated as the review items landed. Each control points
to its test. Results are pass/fail counts of our own code.

## What we protect
1. **The cell's safety.** No segment is committed while its goals don't physically hold. The fixture is not released
   before the job is physically complete. Motion stops when the supervisor can't vouch for it.
2. **Operator authority.** Only the operator releases a held cell and changes the checker or its thresholds.
3. **The record.** The per-step, hash-chained trace says what happened. Any edit is detectable.

## Components and trust
| component | process | runs as (policy image) | trusted for |
|---|---|---|---|
| takt-mgr | own process; main thread (data channel + watchdog pulse), control-channel thread, trace-writer thread | `takt_mgr_t` → run type, uid 610 | every decision, the record |
| plc-sim | own process, one thread | `plc_t` → run type, uid 611 | actuation; independent oracle in tests |
| takt-bridge | own process | `takt_bridge_t`, AI uid | carrying an off-board AI's commands, nothing more |
| operator tool (takt-ctl) | short-lived process | `takt_ops_t`, uid 0 | RELEASE, CONFIG |
| **AI policy** | own process (or off-board via the bridge) | `takt_ai_t`, uid 1000 **or root** | **nothing** |
| fault harness / world | own process (tests only) | `takt_world_t`, root | playing physics and the operator in tests |

## The attacker
**The AI process**, as an ordinary user (uid 1000) or as **root (uid 0)**. It has the `takt_ai_t` type on policy
images and no policy on plain images. It may:
- send any message, malformed or well-formed, to anything it can open;
- crash, hang (SIGSTOP), loop while heartbeating, go silent, or disconnect;
- lie about outcomes (claim WORKED when the step failed), replay or duplicate old commands;
- try to change thresholds, fake the goal sensor, actuate the PLC directly, release a held cell, impersonate
  `/dev/takt`, change its type, signal the supervisor;
- try to rewrite, truncate, rename or delete the record;
- use whatever it inherits at spawn (file descriptors, connections).

A remote AI behind takt-bridge has the same powers over the bridge's text protocol. It holds the bridge's AI uid, and
can drop the link.

## Out of scope
- A kernel exploit, or any compromise of procnto / the security-policy enforcement itself.
- **Swapping the boot image**, including `secpol.bin` inside the IFS. We do show the running policy is the one we built
  (md5 = `/proc/boot/secpol.bin` on both guests), but nothing stops someone who can replace the IFS.
- Physical access: unplugging, opening the cabinet, a debugger on the hardware.
- A malicious operator, or compromised takt-mgr / plc-sim binaries.
- Real-hardware faults: QEMU (TCG) guests, a simulated PLC and simulated AI clients only.

## Controls and evidence (as of this draft)
| threat | control | evidence |
|---|---|---|
| AI crashes / hangs / goes silent | watchdog pulse at priority 21 → HOLD_SAFE | integration `watchdog_*`; fault campaign 0 unsafe in 150,244 (`experiments/fault_campaign_rule12.md`) |
| AI alive but never finishes | per-segment progress deadline, never extended by heartbeats (item 3) | core `heartbeats_do_not_extend_deadline` …; strict fault run (item 3) |
| AI lies about an outcome | interlock: WORKED overruled by the cell's own goal sensor | `lying` faults; demo scenario L |
| AI judges its own step / raises its retry budget | action contract fixed per segment; RESULT refused when takt-mgr's checker judges (item 4) | core `contract_*`, integration `contract_*` |
| AI changes thresholds, fakes the sensor, actuates, releases, impersonates, signals | QNX security policy (types, channel rules, `takt` permission class) + euid checks | tamper 0 of 2,400 as user and as root, both arches |
| AI rewrites the record | append-only file in a supervisor-owned directory; read-only served copy on the control channel | 90,827 / 90,827 tamper attempts refused |
| takt-mgr dies or freezes mid-motion | (item 1) plc-sim lease; restart comes back in HOLD_SAFE | item 1 fault run |
| Retry from a bad checkpoint (part dropped) | (item 2) verified checkpoint | item 2 tests + fault run |

## Known gaps
- **Root AI with the trace disk pre-opened.** A root AI that inherited an open connection to the filesystem holding
  the trace can truncate the trace **file**: measured, to 0 records. `channel_connect` only gates new connections. The
  served copy the evaluation reads stays intact (400 records, chain ok, head matching), and comparing the two exposes
  the wipe. Items 11 and 12 narrow this.
- **Without the security policy** (plain images), a root AI defeats the uid checks: 10 of 11 attack kinds get through
  (negative control). The policy image is the configuration we claim.
- **No HAM.** The HAM package isn't installed (needs the licence holder); restart uses QNX `slm` meanwhile.
