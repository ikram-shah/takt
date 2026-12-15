# Takt experiment system — design (2026-12-07)

The system runs batches of checker configs, gates them on held-out data, reports what was learned in counts, and
keeps nothing unless a separate read-only judge agrees. It is plain Python. Only the judge, the held-out sim-type
author and the dataset hunt are subagents, and none of them is in the run loop.

Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0

## 1. Layout

```
experiments/system/
  DESIGN.md          this file
  datasets.md        dataset hunt (subagent): real robot data with post-step checks, licence, size
  provenance.py      config hash, data SHA-256, git commit (+ dirty flag)
  data.py            dataset adapters -> one table shape (below)
  splits.py          search / validation / sealed by group; split hashes; validation-look ledger
  features.py        named feature sets per dataset (each tagged: reads_after_step yes/no)
  models.py          model zoo (GBM, bag, logistic, good-only novelty)
  cuts.py            cut rules (global conformal, per-type, per-task, per-noise-cell re-set)
  gates.py           FROZEN gates; its SHA-256 goes into every report
  escapes.py         bad parts escaping per 1,000 cycles after retry + second check
  triage.py          every miss -> learnable-from-recorded | needs-a-missing-signal; ceiling per dataset
  runner.py          batch runner: headless, niced, thread-capped, resumable
  report.py          per-batch report.md + report.json
  sealed_run.py      one-shot sealed scoring; refuses without a judge approval file; refuses twice
  sim/sensors.py     sim sensors from the part's end state: none, verify tap, part camera
  sim/heldout_types.py  held-out failure types, written by a subagent that never sees checker code
  sim/lab.py         sim sensor lab + train-on-sim / test-on-REASSEMBLE gap check
  batches/*.json     batch files
  judge/              (judge instructions: not published)
runs/system/          (git-ignored) caches, results, ledgers, sealed copies, reports' raw scores
experiments/system/reports/<batch>/report.{md,json}, judge.md   (committed)
```

## 2. Table shape (every dataset)

| field | meaning |
|---|---|
| `y` | 1 = failure |
| `ftype` | failure type (REASSEMBLE verb, HSR outcome, DROID: `none`, sim: mode) |
| `group` | the leak unit: REASSEMBLE recording, HSR trial, DROID scene, sim cycle block |
| `chain`, `order`, `retried`, `next_row` | REASSEMBLE only: part chains, the operator's next attempt (for escapes and leak control) |
| `task` | HSR handover direction; sim noise cell |
| `X[featureset]` | built by `features.py`, cached under `runs/system/cache/` |

Datasets: `reassemble`, `hsr`, `droid:<lab>` (the 7 dev labs), `sim:<sensor>` (always labelled SIMULATION).
Kinova and the plateau sealed sets stay sealed and are never loaded.

## 3. Splits (`splits.py`)

- Per dataset, groups are shuffled with a fixed seed into **search 60% / validation 20% / sealed 20%**. The split
  file records the group lists and their SHA-256; a changed hash stops the runner.
- **Search:** every config in a batch runs 5-fold GroupKFold on the search split. Out-of-fold scores pick the cut
  and rank the configs.
- **Validation:** at most **3 looks per batch** (top-3 by search score, plus the incumbent, which doesn't count as
  a look). Train on all of search, cut from search out-of-fold good scores, score validation. Each look goes into
  `runs/system/looks.jsonl`, and the report states looks used / allowed. Gates decide on validation only.
- **Sealed:** written once to `runs/system/sealed/<ds>.npz`, hash-locked in `splits.json`. Only `sealed_run.py`
  opens them. It needs `runs/system/approvals/<batch>__<cfghash>.json`, holding the judge's verbatim PASS, and it
  refuses to run a second time for that dataset.
- **Honesty label:** earlier project rounds have seen REASSEMBLE, HSR and DROID dev data. The system's sealed 20%
  of those is "held out from this system", not fresh. Sim sealed sets use new seeds and are fresh. The report
  carries the label.

## 4. Gates (`gates.py`, frozen; its SHA-256 goes into the report)

A config is kept for a dataset only if all of these pass on validation:

1. **False alarms:** under 1% (point estimate), with the Wilson 95% CI reported.
2. **No failure type drops:** against the incumbent, every type with ≥ 50 failures in validation must catch at
   least as many (strict ≥).
3. **Small types:** a type with under 50 failures is reported but never decides anything.
4. **Wilson CIs:** every rate in the report carries a Wilson 95% interval.
5. **Shuffled-label leak test:** the same pipeline on group-shuffled labels (search split, out-of-fold) must give
   AUC < 0.60 and catch at the 1% point with a Wilson lower bound ≤ 2%.
6. **Split hygiene:** no group in two of search/validation/sealed, and none in two CV folds (asserted and reported).
7. **Operator-retry leak control (REASSEMBLE):** catch on failures the operator did not retry must be ≥ the
   incumbent's. A feature set tagged `reads_after_step` is reported but never kept.
8. **Must beat the incumbent:** more validation catches than the incumbent at the 1% point.

"Too good" flags (for the judge, not automatic fails):
- validation catch more than 10 points above search catch;
- catch ≥ 97% on real data;
- shuffled AUC ≥ 0.55;
- any type at 100% with ≥ 50 failures on real data.

## 5. Reports (`report.py`)

Each batch writes `report.md` and `report.json` with:

- **Provenance:** gates SHA, split SHAs, git commit, and the config hash plus data SHA of every run.
- **Top configs:** for each dataset, raw counts — caught/failures and flagged/good at the 1% and 5% points, with
  Wilson CIs, per type, and unseen-type catch where defined.
- **Gate table:** pass/fail per gate, per validated config.
- **Escapes:** bad parts escaping per 1,000 cycles after Takt's retry plus a second check.
  - REASSEMBLE: measured on real chains with the observed retry, as a lower–upper pair.
  - HSR: a lower bound from first-check misses.
  - DROID: first-check misses per 1,000.
  - SIMULATION: the retry drawn from the same generator.
- **Miss triage:** every validation miss of the best config is sorted.
  - *Learnable-from-recorded:* some config in the batch catches it out-of-fold at the 1% point. This is the union,
    so it is an upper bound.
  - *Needs a missing signal:* missed by every config, then named by rule — the post-step part state (operator
    retried), post-release state (place), a scene camera (HSR robot→human drop), force/torque (DROID), or
    "unknown".
  - *Ceiling per dataset:* (caught + learnable) / failures.

## 6. Simulation as a sensor lab (`sim/`)

Always labelled SIMULATION.

- **Part end state:** every cycle has one (seat fraction, present, tilt, lateral offset). `sensors.py` turns it into
  the sensor channels:
  - `none`: robot channels only;
  - `tap`: a verify tap, as in plateau v2;
  - `cam`: a part camera — a noisy seat-depth and tilt estimate, with occlusion and a pixel floor.
  - The report shows what each sensor buys: catch at the 1% point on dev types and on held-out types.
- **Held-out types:** `heldout_types.py` is written by a separate subagent from published robot-failure taxonomies.
  - The subagent sees only the generator API and the part-state contract, never checker, feature or gate code.
  - The types are used only as unseen types, never in training.
- **Sim-to-real gap:** train on sim insert cycles and test on REASSEMBLE inserts (validation split), in a shared
  feature space (F/T statistics). The report gives AUC and catch at the 1% point, both with the sim cut and with
  the cut re-set from REASSEMBLE good inserts.

## 7. Provenance (`provenance.py`)

Each result file stores:
- `config_sha` (SHA-256 of the canonical JSON config);
- `data_sha` (SHA-256 of the dataset cache plus the split file);
- `git_commit`, plus `git_dirty`;
- `gates_sha`, the timestamp and the runtime.

## 8. Judge (fixed instructions, not published)

- **Who runs it:** a read-only subagent (no writes, no network) reads `report.json`, `report.md`, `gates.py` and
  the raw result files.
- **What it checks:** that every kept claim satisfies every gate from the raw counts, that the arithmetic is right
  (recomputing the Wilson CIs), that the provenance is present, and that the looks stayed under the cap. It names
  any "too good" pattern.
- **Verdict:** per dataset — PASS, FAIL or QUERY, with reasons.
- **What happens next:** the builder saves the verdict verbatim as `judge.md`. The incumbent is updated, and any
  sealed approval written, only from a PASS. A FAIL or QUERY keeps the old incumbent.

## 9. Runner (`runner.py`)

- **Command:** `python -m experiments.system.runner batches/<name>.json` (or a direct path).
- **Priority and threads:** it calls `os.nice(10)` and caps the BLAS/OMP threads to 4. Independent configs run in
  a `ProcessPoolExecutor` sized to free cores − 2.
- **Resumable:** each config writes `runs/system/batches/<batch>/<dataset>__<config_sha>.json` on finish and is
  skipped when that file exists. Gates and the report run after all configs finish.
- **Batch file:** `{name, datasets, configs: [{features, model, cut}], validate_top: 3}`. Configs are expanded as
  the cross product unless listed explicitly.

## 10. Dataset hunt (`datasets.md`)

A subagent searches for real robot datasets that record a check after the step: verify taps, post-insertion images,
part-present sensors, or force on release. It records licence, size, sensors and labels for each. Nothing is
downloaded in the hunt, and nothing over 5 GB is fetched without asking.

## 11. Out of scope / honest limits

- No new fresh real sealed data exists yet. Fresh real numbers need new episodes (DROID labs not yet fetched) or a
  dataset from the hunt.
- The ceiling is an upper bound: a union over configs, at the 1% point.
