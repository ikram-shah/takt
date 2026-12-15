# Takt

**The robot's AI says "done". Takt makes sure the cell agrees before the next station.**

Learned robot policies get most steps right and some wrong, and nobody can say in advance which. Takt runs on QNX 8.0
as a resource manager, `/dev/takt`. After each step of a task (grasp, lift, insert), the cell's checker says whether
the step worked, and Takt decides:

- **COMMIT**: the step worked, with fresh evidence. The part moves on.
- **RECOVER**: it failed, and there's time and a retry left. Retry at this station.
- **HOLD_SAFE**: not sure, no evidence, out of time, or the AI stopped responding. Stop the line and call a person.
  Only an operator can restart it.

The AI can't decide any of this itself. Takt runs as its own QNX process; QNX's security policy lets only the checker
hand Takt a verdict, and only an operator release a hold, even when the AI runs as root. Every decision goes into a
hash-chained record that the AI can read but not change.

Built during the QNX Global Hackathon 2026 (Robotics & Medical), from 2026-12-05.

## Judges, start here

Video: https://youtu.be/74r08laTx3E

**1. The app, no install:** https://takt-check.web.app

It runs Takt's own C decision code, compiled to WebAssembly, in your browser. Pick one of 9 failure cases, switch Takt
off and on, and play the same step; drive Takt yourself; or check a record written on QNX 8.0 and change one byte to
see the hash chain break.

**Two separate numbers.** Takt doesn't spot misses itself; the cell's checker does, and Takt makes sure the checker's
verdict is the one that counts. So we measure two things, separately:

- **Does anything get past Takt?** On QNX 8.0 we injected 150,244 faults into the AI, its connection to Takt and its
  checker: 0 unsafe outcomes ([CLAIMS](CLAIMS.md) Q1).
- **How often does the checker spot a real miss?** On sealed real robot recordings it caught 40 of 65 failed steps and
  wrongly flagged 1 of 24 good ones ([CLAIMS](CLAIMS.md) R1). That's not factory grade yet. When the checker can't
  tell, Takt stops the line and calls a person.

One lesson from getting there: simulation didn't carry over to real data (AUC 0.41), so we only count results on
sealed real recordings.

**2. On your own QNX 8.0** (needs your own QNX SDP 8.0 licence; the non-commercial licence is free). From a clone of
this repo, `cd` into it and run:

```sh
source <your SDP folder>/qnxsdp-env.sh
./judge.sh
```

It builds Takt with your SDP, builds QNX's own QEMU image, boots an x86_64 and an aarch64le guest, and replays the same
9 cases over `devctl()` against `/dev/takt`. It prints one PASS or FAIL line per case, then, for each guest,
`8/9 scenarios match on QNX 8.0 (<arch>)`. All 9 end safely: 8 match the browser exactly, and the ninth (a result
that arrives after the step's time is up) is held earlier by the QNX kernel timer, so the late result is refused
([CLAIMS](CLAIMS.md) Q12). No QNX image is shipped: the licence doesn't allow handing out copies.

```sh
./demo/story.sh x86_64
```

It plays the recorded story behind the app's record check on a running QNX guest: a commit, a retry, the AI going
silent, a checker the cell's own sensor overrules, the AI's own verdict refused, and Takt killed mid-step and
restarted by QNX's launch manager into HOLD. It prints one `PASS` or `FAIL` line per check, then `story: 0 failed
checks`. It needs a booted guest reachable over ssh (see the variables at the top of the script).

**3. Read the evidence:** [`CLAIMS.md`](CLAIMS.md) maps every number to a file and line;
[`docs/QNX_CODE_TOUR.md`](docs/QNX_CODE_TOUR.md) shows the QNX-specific code with file, function and lines.

## Run it with an AI agent

This repo includes an `AGENTS.md` with the exact commands and expected output, so you can hand the check to a coding agent. From a fresh clone, tell it:

> Follow AGENTS.md: run the checks under "Check it without QNX" and report each result line.

Pass looks like this: all 9 scenarios match, 11 problems get through without Takt and 0 with it, the UI test exits cleanly, and the core's hash matches `BUILD.json`. If you have a QNX SDP 8.0 licence, the agent can also run `./judge.sh`, which prints 8 of 9 matching exactly on each QEMU guest. The ninth ends safely too, held earlier by the QNX kernel timer, and the output says why.

## What was tested on QNX 8.0

| what | result | source |
|---|---|---|
| Faults injected into the AI, its connection and its checker (both guests) | 0 unsafe in 150,244 injected faults; 95% upper bound on the unsafe rate 0.0020% | CLAIMS Q1, Q2 |
| The AI tries to change Takt's record during those faults | 90,348 attempts, all refused | CLAIMS Q7 |
| Attempts to change Takt's rules (12 attack kinds × 200), as a normal user and as root | 0 of 2,400 each | CLAIMS Q6 |
| Takt itself killed, frozen or cut off mid-step | 160,800 trials: the line never moved on; slm restarted Takt into HOLD after every kill | CLAIMS Q11 |
| Full test suite on 4 guest images | 104 of 104 on each | CLAIMS Q9 |
| Who may hand Takt a verdict | only the checker's security type; the AI, the bridge, the operator and root are refused | CLAIMS Q14 |

All QNX results are pass/fail counts of our own code, under our own test conditions. The QNX licence doesn't allow
publishing timing or performance figures, so there are none here, and no comparison with another operating system.

## Build and run

| | |
|---|---|
| QNX SDP | 8.0.0, build `8.0.0.00141T202311271501L` (baseline package `com.qnx.qnx800`) |
| Compiler | `qcc` with gcc 12.2.0 (`gcc_ntox86_64`, `gcc_ntoaarch64le`) |
| Guests | QNX 8.0 on QEMU (`qemu-system-x86_64`, `qemu-system-aarch64`), **x86_64** and **aarch64le** |
| Images | built by `judge.sh` with `mkqnximage` from your own SDP; never shipped |
| SDP host tools | x86_64 Linux; on other hosts, run them in an x86_64 Linux container and set `TAKT_SDP_EXEC` (see the top of `judge.sh`) |

From a clone of this repo, `cd` into it and run:

```sh
source <your SDP folder>/qnxsdp-env.sh
cd qnx && make ARCH=x86_64        # binaries in qnx/build/x86_64/
make ARCH=aarch64le               # binaries in qnx/build/aarch64le/
cd .. && ./judge.sh               # build, image, boot and replay the 9 cases on both guests
```

Without QNX, the decision core's state-machine tests build with any C compiler:

```sh
cc -std=c11 -Iqnx/include -Iqnx/src qnx/src/takt_core.c qnx/src/takt_format.c qnx/tests/test_core.c -o test_core && ./test_core
```

The browser checks (no QNX) are in [`AGENTS.md`](AGENTS.md).

## Layout

| path | what |
|---|---|
| `qnx/` | the QNX side: `takt-mgr` (`/dev/takt`), `plc-sim`, `takt-bridge`, the checker interface, tests, evidence |
| `wasm/` | the same decision core built for the browser |
| `judge-app/` | the app at https://takt-check.web.app, with its tests |
| `tools/` | the scenario client and record export used by `judge.sh` and `demo/story.sh` |
| `demo/` | `story.sh`, the recorded QNX story |
| `experiments/`, `evidence/` | fault campaigns, checker experiments and their results |
| `takt/sim/` | the simulation rollout code used in early experiments |

scikit-learn is used only by the checker experiments in `experiments/`; MuJoCo only by the simulation code in
`takt/sim/`. Neither is part of the QNX side or the app.

## Licence

Takt is licensed under the [Apache License 2.0](LICENSE). © 2026 Ikram Shah. See [`NOTICE`](NOTICE): the app uses IBM
Plex Sans and IBM Plex Mono under the SIL Open Font License 1.1 (licence text in `judge-app/public/fonts/`).

- **QNX** is a trademark of BlackBerry Limited. This repository contains no QNX SDP files, licence keys or QEMU images.
  Building the QNX side needs your own SDP 8.0 installation and licence.
- Real robot data: each dataset's licence as stated at source is listed in
  [`evidence/goal02/REAL_DATA.md`](evidence/goal02/REAL_DATA.md); no dataset files are in this repo.
