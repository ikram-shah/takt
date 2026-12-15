# AGENTS.md

Instructions for an AI coding agent (or a person) checking this repo from a fresh clone.

## What this repo is

Takt is a QNX 8.0 resource manager (`/dev/takt`) that decides, after each robot step, whether the step is committed, recovered at the station or held for a person. The same decision core is compiled to WebAssembly, so the browser app and the tests below run the exact rules that run on QNX.

## Check it without QNX (any machine with Node.js 18 or newer)

Run from the repo root:

    cd judge-app
    node tests/run-vectors.mjs public/core/takt_core.wasm

Expected: one `PASS` line for each of the 9 scenarios (`clean`, `missed-then-ok`, `retry-storm`, `out-of-time`, `hung-policy`, `stale-sensor`, `duplicate-id`, `unsure`, `ai-release`), then `all scenarios match`. Exit code 0.

    node tests/run-baseline.mjs public/core/takt_core.wasm

Expected: one `ok` line per scenario, ending with `total without Takt: 11; scenarios where Takt let one through: 0`. Exit code 0.

    npm install --no-save jsdom
    node tests/ui-smoke.mjs "$PWD/public/"

Expected: exit code 0, no errors printed. The test drives the page with the real core; its last line is `dial hidden: true | shown text:` (the threshold dial stays hidden because its data file is not in this repo). The folder argument must be an absolute path ending in `/`.

    shasum -a 256 public/core/takt_core.wasm

Expected: `31eaf18fd3490b3f17adc5ebf17a4291467dab21ae32be1a6463d2fbfa8c9ddf  public/core/takt_core.wasm`, the same hash as `sha256` in `public/core/BUILD.json`.

Pass means all four match. Any `FAIL` line or a non-zero exit code is a failure: report the scenario id and the line printed.

## Check it on QNX 8.0 (needs your own QNX SDP 8.0 licence)

The SDP and QEMU images are not in this repo and must not be added. With SDP 8.0.0 installed:

    source <your SDP folder>/qnxsdp-env.sh
    ./judge.sh

`judge.sh` builds Takt with `qcc` (gcc 12.2.0), boots QNX 8.0 on QEMU (x86_64 and aarch64le guests) and runs the same 9 scenarios against `/dev/takt`. If your SDP host tools run in a container, see the `TAKT_SDP_*` variables at the top of the script.
Expected on each guest: eight `PASS` lines and one `FAIL  out-of-time` with the note `result: expected HOLD/budget, got REFUSED/budget`, then `8/9 scenarios match on QNX 8.0 (x86_64)` and `8/9 scenarios match on QNX 8.0 (aarch64le)`. The ninth ends safely too: a result that arrives after the step's time is up is refused on QNX, because the kernel timer has already held the step. So all 9 end safely, and 8 match the browser exactly.

    ./demo/story.sh x86_64

Needs a running QNX guest reachable over ssh (see the variables at the top of the script). Expected: one `PASS` line per check, including `PASS 7a the AI can't hand Takt its own verdict (RESULT refused: not_authorised)`, `PASS 8b it came up HOLD_SAFE (restart), line stopped and latched`, `PASS 8d the AI can't release the cell` and `PASS record: one chain across the restart (verified on the host)`, then `story: 0 failed checks`.

## Rules for agents working in this repo

- Never add the QNX SDP, licence files, QEMU images or any key or secret.
- Don't publish timing or performance figures for QNX, and don't compare QNX with another OS.
- Every number in README.md and CLAIMS.md has a source listed in CLAIMS.md. If you change a number, change its source row too.
- Sealed evaluation data stays sealed: `evidence/goal02/SEALED_MANIFEST.json` holds hashes only.
