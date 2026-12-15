# CLAIMS.md

Every number on the judge app (https://takt-check.web.app), in the README and in the video, with where it comes from.
A source is a file and line in this repo, or an outside publication. If a number isn't in this table, we don't claim it.

Scope tags: **QNX** = measured live on QNX 8.0 guests (QEMU, x86_64 and aarch64le) · **REAL** = real robot recordings,
scored offline, not on QNX · **SIM** = simulation only · **APP** = runs in your browser.

## On QNX 8.0
| # | Claim | Where used | Source | Status |
|---|---|---|---|---|
| Q1 | 0 unsafe outcomes in 150,244 injected faults (195,600 trials), both architectures | App "Proof", README, video | `experiments/fault_campaign_rule12.md:11`; table `:19` | OK (QNX) |
| Q2 | 95% upper bound on the unsafe rate: 0.0020% per fault (rule of three, 3/150,244) | README | `experiments/fault_campaign_rule12.md:14` | OK (QNX) |
| Q6 | 0 of 2,400 attempts to change Takt's rules as a normal user (uid 1000), and 0 of 2,400 as root, on each guest | App "Proof", video | `experiments/evals_final_dec8.md:13`, `:14`; raw: `qnx/evidence/*/secpol/final/attack-matrix.txt` | OK (QNX). 2,400 = 12 attack kinds × 200. Known gap, also stated in the app: a root AI that already holds an open connection to the record's filesystem can damage the record file (801 of 2,400, `experiments/evals_final_dec8.md:15`); Takt's own copy and the hash chain show it |
| Q7 | 90,348 record-tamper attempts by the AI during the fault campaign, all refused | README | `experiments/fault_campaign_rule12.md:13`; table `:25` | OK (QNX) |
| Q9 | Full test suite: 104 of 104 tests pass on each of 4 guest images (plain and security-policy, both architectures) | README | `experiments/evals_final_dec8.md:10`, `:11` | OK (QNX). Later builds run more tests (logs in `qnx/evidence/`) |
| Q11 | 160,800 times Takt itself was killed, frozen or cut off mid-step: the line never moved on (0 unsafe commits, 0 unsafe releases, 0 resumes after the fault); the launch manager (slm) restarted Takt into HOLD after every kill sent, 53,756 of 53,756 | App "Proof", video | `experiments/fault_campaign_rule12.md:43` (trials), `:48` (0 · 0 · 0 · 0), `:47` (slm restarts) | OK (QNX). 118 stops came later than the test's oracle expected (mostly the cell simulator's own lease thread not being scheduled); the line still did not move on (`:49`, `:50`) |
| Q12 | The 9 judge scenarios on QNX: all 9 end safely; 8 match the browser exactly; the ninth (out-of-time) is held earlier by the QNX kernel timer, so the late result is refused | App "Proof", README, AGENTS.md | `experiments/judge_vectors.md:205`–`206`; output: `experiments/evidence/judge_dec11/x86_64_vectors_names.txt`, `aarch64le_vectors_names.txt` (last line "8/9 scenarios match") | OK (QNX) |
| Q13 | Stale evidence can't commit; a repeated action ID gets the same reply and no second action | App, README | `qnx/tests/test_core.c:674`, `:684`, `:711`, `:744` (stale evidence); `:766`, `:776`, `:787` (action IDs) | OK (tests pass on both guests, `qnx/evidence/*/test_run_dec10.log`) |
| Q14 | Only the checker's security type can hand Takt a verdict (RESULT); the AI, the bridge, the operator and root are refused | App "Why QNX", README | `qnx/src/takt_mgr.c:208`–`210` (`result_sender_allowed`), `:441`; `qnx/tests/test_integration.c:416`, `:782`, `:1035`; write-up `experiments/result_sender.md` | OK (QNX) |

## Real robot recordings (scored offline, not on QNX)
| # | Claim | Where used | Source | Status |
|---|---|---|---|---|
| R1 | Sealed set: the checker caught 40 of 65 failed steps (62%, Wilson 95% CI 49–72%) and wrongly flagged 1 of 24 good steps | App "Proof" ("about 6 in 10"), README, video | `evidence/goal02/MORNING.md:33`; dataset: `evidence/goal02/REAL_DATA.md:15` (Handover Failure Detection, Toyota HSR); sealed-set note `evidence/goal02/REAL_DATA.md:45` | OK (REAL). Not factory grade |
| R2 | DROID RAIL sealed: 133 of 457 failures caught, 0 of 251 good flagged (1% false-alarm point) | README | `evidence/goal02/MORNING.md:34` | OK (REAL) |
| R3 | DROID TRI sealed: 60 of 331 failures caught, 1 of 240 good flagged (1% false-alarm point) | README | `evidence/goal02/MORNING.md:35` | OK (REAL) |
| R6 | 23,098 real recorded runs from 6 public datasets; each dataset's name, link and licence as stated at source | README | `evidence/goal02/REAL_DATA.md:49`; dataset table `:12`–`:27` | OK (REAL) |
| — | Sealed-set hashes (no data) | — | `evidence/goal02/SEALED_MANIFEST.json` | hashes and row counts only |

## Simulation only
| # | Claim | Where used | Source | Status |
|---|---|---|---|---|
| S1 | With a verify sensor, the checker caught 2,279 of 2,400 failed inserts (95%) and wrongly flagged 41 of 6,000 good ones (0.7%), on a fresh sealed simulation set | App "Proof" (as a lesson), video | `evidence/goal02/MORNING.md:40` (set), `:45` (result); result file `evidence/goal02/sim_tap__sim_fresh.json` | OK (SIM). Always shown next to S2 |
| S2 | Simulation didn't carry over to real data: a checker trained in simulation scored AUC 0.41 on real inserts | App "Proof", README, video | `evidence/goal02/MORNING.md:10` | OK (SIM) |

## Judge app (runs in your browser)
| # | Claim | Where used | Source | Status |
|---|---|---|---|---|
| A1 | The browser's decisions come from Takt's own C decision core, compiled to WebAssembly | App footer, README | `wasm/wasm_api.c`; `judge-app/public/core/BUILD.json:21` (sha256 of `takt_core.wasm`; its sources are listed in the same file) | OK (APP) |
| A2 | 9 test cases with known right answers; all 9 match in the browser | App "Try it", README | `judge-app/public/vectors/scenarios.json`; `judge-app/tests/run-vectors.mjs` | OK (APP) |
| A3 | Takt off vs on across the 9 cases: 11 problems get through without Takt, 0 with it. "Takt off" is a small JavaScript model of a normal cell that believes the AI, not a recorded system | App hero and "Try it", README | `judge-app/tests/run-baseline.mjs`; `judge-app/public/js/baseline.js`; output `experiments/evidence/judge_dec11/baseline_takt_off_vs_on.txt:10` | OK (APP) |

## Outside sources
| # | Number or quote | Where used | Source | Status |
|---|---|---|---|---|
| O1 | 96% success reported for a humanoid robot pilot sorting parts at two car plants, November 2026 (number of attempts not published) | App "The problem", video | Google DeepMind, Gemini Robotics 2.5 announcement, 10 Nov 2026 (proof-of-concept kitting trials at two car plants); reported by Tech Times and A3, 11 Nov 2026 | OK, checked 15 Dec 2026 |
| O2 | 40,000 misses per million parts | App "The problem", video | Our arithmetic from O1: (1 − 0.96) × 10^6. Labelled "not a like-for-like comparison" | OK |
| O3 | 22 misses per million parts when people pick parts at a car maker | App "The problem", video | Fager et al., International Journal of Production Research 59(18):5525–5539, 2021, Case A (automotive kit preparation) | OK, checked 15 Dec 2026 |
| O4 | The EU Machinery Regulation 2023/1230 applies from 20 January 2027; for machinery whose control system learns, it asks for data on its safety-related decisions to be recorded and for the machine to stay correctable at all times | App "Why now" | Regulation (EU) 2023/1230, Art. 54 (date of application, per EU-OSHA); Annex III, section 1.2.1 (recording of data on the safety-related decision-making process; possible at all times to correct the machinery). Takt itself is not certified | OK, checked 15 Dec 2026 |
| O5 | Quote from Thomas Brown, Jabil | Video | R&D World, article by Brian Buntz, 19 May 2026 | source as cited; not re-opened for this table |
| O6 | "But the reality of the situation is that currently AI is not robust enough to meet the requirements of the market." Melonee Wise, former chief product officer at Agility Robotics | App "The problem", video | IEEE Spectrum, article by Evan Ackerman, 11 Sep 2025 (https://spectrum.ieee.org/humanoid-robot-scaling) | source as cited; not re-opened for this table |
| O7 | Auburn University and KITECH | Video | Announcement, 30 Nov 2026 | source as cited; not re-opened for this table |
| O8 | Checking a step isn't new (prior art) | App "How it works", video | Kim et al., "Learning-augmented robotic automation for real-world manufacturing", arXiv 2604.22235, 2026 | title confirmed |
| O9 | DROID dataset licence: CC BY 4.0 | `evidence/goal02/REAL_DATA.md` | Khazatsky et al., DROID, arXiv 2403.12945 (licence stated in the paper) | as stated in the paper |

## What we don't claim
- No timing or performance figures for QNX: the QNX licence doesn't allow publishing them.
- No comparison of QNX with another operating system.
- No real-data detection number other than R1–R3; the simulation result (S1) is shown only next to S2.
- Takt is not a safety system and is not certified; safety stays with the cell's own safety controller.
