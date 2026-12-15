# Real data used by the Takt checker

> A three-way pass over the sealed splits (2026-12-10) was withdrawn on 2026-12-11: the sealed splits had been opened twice, the second time without the judge's approval, so it is not a held-out result. It is not reproduced here.

> **Corrected 2026-12-11 by a re-check** (`experiments/system/verify_real_data.py`):
> - UR5-Fail is **55** episodes, not 44. The 44 counted only the working cache's episode groups and missed the 11 sealed episodes.
> - The run total is therefore **23,098**, not 23,087.
> - Every other number was recomputed from the files and matches.

Written 2026-12-10 from the code, caches, `experiments/system/splits/SEALED_MANIFEST.json` (SHA-256 re-checked today) and the one-shot `.DONE` markers. Every licence is quoted as it is stated at the source.

| dataset (official name) | source | licence at source | real runs · steps used | failures / successes | split | sealed opened · SHA check | result |
|---|---|---|---|---|---|---|---|
| REASSEMBLE (Sliwowski, Jadav, Stanovcic et al., 2025) | https://researchdata.tuwien.ac.at/records/0ewrv-8cb44 | "cc-by-4.0" (TU Wien record rights) | 149 recordings · 4,586 action segments (of 4,847 extracted; the 261-segment locked test is excluded) | 474 / 4,112 | dev 2,712 (273 f) · val 896 (82 f) · sealed 978 (119 f) | 1× (three-way, 2026-12-10); SHA ✓ | no binary checker passes the gates · sealed three-way: let through 3/119 [0.9–7.1%]; decided 552/978; correct 542/552 [96.7–99.0%] |
| Handover Failure Detection (Thoduka, Hochgeschwender, Gall, Plöger, 2024) — Toyota HSR trials | https://doi.org/10.5281/zenodo.10708763 | "cc-by-4.0" (Zenodo record) | 445 trials | 326 / 119 | dev 267 (196 f) · val 89 (65 f) · sealed 89 (65 f) | 2× (binary 2026-12-08; three-way 2026-12-10); SHA ✓ | sealed binary 40/65 at 1/24 good flagged · sealed three-way: let through 2/65 [0.9–10.5%]; decided 50/89; correct 46/50 [81.2–96.9%] |
| Handover Failure Detection — Kinova Gen3 trials | https://doi.org/10.5281/zenodo.10708763 | "cc-by-4.0" (Zenodo record) | 144 trials | 107 / 37 | exam group (partly exposed before the exam) | 1× (goal-06 exam); SHA recorded at sealing | **do not use** (the Kinova exam result is withdrawn) |
| DROID raw 1.0.1 — CLVR | https://droid-dataset.github.io (raw 1.0.1: gs://gresearch/robotics/droid_raw/1.0.1) | unconfirmed at source (project page, GitHub README and TFDS catalog show no licence; the project's earlier notes cite the DROID paper as CC BY 4.0; a third-party Hugging Face mirror tags apache-2.0) | 866 episodes | 433 / 433 | dev 546 (278 f) · val 231 (113 f) · sealed 89 (42 f) | 2× (binary, three-way); SHA ✓ | sealed binary 15/42 at 0/47 · sealed three-way: let through 0/42 [0.0–8.4%]; decided 23/89; correct 23/23 [85.7–100.0%] |
| DROID — RAIL | https://droid-dataset.github.io (raw 1.0.1: gs://gresearch/robotics/droid_raw/1.0.1) | unconfirmed at source (project page, GitHub README and TFDS catalog show no licence; the project's earlier notes cite the DROID paper as CC BY 4.0; a third-party Hugging Face mirror tags apache-2.0) | 3,961 episodes | 2,959 / 1,002 | dev 2,298 (1,733 f) · val 955 (769 f) · sealed 708 (457 f) | 2×; SHA ✓ | sealed binary 133/457 at 0/251 · sealed three-way: let through 2/457 [0.1–1.6%]; decided 144/708; correct 142/144 [95.1–99.6%] |
| DROID — TRI | https://droid-dataset.github.io (raw 1.0.1: gs://gresearch/robotics/droid_raw/1.0.1) | unconfirmed at source (project page, GitHub README and TFDS catalog show no licence; the project's earlier notes cite the DROID paper as CC BY 4.0; a third-party Hugging Face mirror tags apache-2.0) | 2,756 episodes | 1,756 / 1,000 | dev 1,696 (1,111 f) · val 489 (314 f) · sealed 571 (331 f) | 2×; SHA ✓ | sealed binary 60/331 at 1/240 · sealed three-way: let through 2/331 [0.2–2.2%]; decided 125/571; correct 121/125 [92.1–98.8%] |
| DROID — RPL | https://droid-dataset.github.io (raw 1.0.1: gs://gresearch/robotics/droid_raw/1.0.1) | unconfirmed at source (project page, GitHub README and TFDS catalog show no licence; the project's earlier notes cite the DROID paper as CC BY 4.0; a third-party Hugging Face mirror tags apache-2.0) | 1,176 episodes | 581 / 595 | dev 1,017 (524 f) · val 115 (40 f) · sealed 44 (17 f) | 2×; SHA ✓ | sealed binary 6/17 at 0/27 (*small*) · sealed three-way: let through 0/17 [0.0–18.4%]; decided 11/44; correct 11/11 [74.1–100.0%] |
| DROID — IRIS | https://droid-dataset.github.io (raw 1.0.1: gs://gresearch/robotics/droid_raw/1.0.1) | unconfirmed at source (project page, GitHub README and TFDS catalog show no licence; the project's earlier notes cite the DROID paper as CC BY 4.0; a third-party Hugging Face mirror tags apache-2.0) | 433 episodes | 217 / 216 | dev 242 (137 f) · val 123 (41 f) · sealed 68 (39 f) | 1× (three-way); SHA ✓ | **excluded** (outcome near-determined by collector) · sealed three-way shown only for completeness: let through 0/39 [0.0–9.0%]; decided 22/68; correct 22/22 [85.1–100.0%] |
| DROID — PennPAL | https://droid-dataset.github.io (raw 1.0.1: gs://gresearch/robotics/droid_raw/1.0.1) | unconfirmed at source (project page, GitHub README and TFDS catalog show no licence; the project's earlier notes cite the DROID paper as CC BY 4.0; a third-party Hugging Face mirror tags apache-2.0) | 206 episodes | 103 / 103 | dev 148 (85 f) · val 18 (3 f) · sealed 40 (15 f) | 1× (three-way); SHA ✓ | FAIL (3 validation failures) · sealed three-way (*small*): let through 0/15 [0.0–20.4%]; decided 7/40; correct 7/7 [64.6–100.0%] |
| DROID — GuptaLab | https://droid-dataset.github.io (raw 1.0.1: gs://gresearch/robotics/droid_raw/1.0.1) | unconfirmed at source (project page, GitHub README and TFDS catalog show no licence; the project's earlier notes cite the DROID paper as CC BY 4.0; a third-party Hugging Face mirror tags apache-2.0) | 374 episodes | 186 / 188 | dev 145 (82 f) · val 210 (93 f) · sealed 19 (11 f) | never; SHA ✓ | excluded (7 scenes: no group split possible) |
| DROID — earlier project seals: exam (AUTOLab, REAL, WEIRD, RAD), plateau v1 (ILIAD, IPRL), v2 (AUTOLab, REAL, WEIRD, RAD), v3 (AUTOLab, REAL) | https://droid-dataset.github.io (raw 1.0.1: gs://gresearch/robotics/droid_raw/1.0.1) | unconfirmed at source (project page, GitHub README and TFDS catalog show no licence; the project's earlier notes cite the DROID paper as CC BY 4.0; a third-party Hugging Face mirror tags apache-2.0) | exam 1,400 · ILIAD 2,297 · IPRL 2,296 · v2 3,819 · v3 2,000 = 11,812 episodes | exam 600 · v1 2,599 · v2 1,819 · v3 1,000 = 6,018 failures / 5,794 successes | each fully sealed (not in any system split) | 1× each (EXAM_RUN.done, 3× FINAL_RUN.done); v1–v3 SHA ✓ vs EXAM.md; exam: EXAM.md hashes the episode list (b4abf826…), not the feature file | results in experiments/plateau.md (e.g. v3 fresh 9/361 at 0/370); no frozen three-way thresholds, so the rule was not applied |
| CRIA, insertion tasks (Joringell/CRIA, 2026) | https://huggingface.co/datasets/Joringell/CRIA | "license: cc-by-4.0" (dataset card) | 600 episodes (4 tasks) | 344 / 256 | block split: dev 360 · val 120 · sealed 120 (65 f); leave-task-out: dev 300 · val 150 · sealed 150 (85 f) | never (both); SHA ✓ | FAIL (labels confounded with collection block); no detection claim |
| UR5-Fail (Pacaud et al., 2026; Guardian OOD bundle) | https://huggingface.co/datasets/paulpacaud/Guardian-FailCoT-OOD-datasets | "license: apache-2.0" (dataset card) | 55 episodes · 131 subtasks (of 140; 9 lack images in the release) | 68 / 63 | dev 84 (44 f) · val 22 (10 f) · sealed 25 (14 f) | never; SHA ✓ | FAIL (0/10 on validation) |
| Robot dataset of successful and failed placement executions (Thoduka, Gall, Plöger, 2021) — Toyota HSR | https://doi.org/10.5281/zenodo.4578539 | "cc-by-4.0" (Zenodo record) | 121 trials | 60 / 61 | release splits only (all failures in one collection block); no system sealed split | n/a | descriptive only: 1–4/60 caught at 0/7 same-block successes flagged |

**Downloaded but not evaluated** (licence confirmed on each record; no result exists):
- AURSAD (Zenodo 4487072, "cc-by-4.0")
- CRIA's other 14 tasks ("cc-by-4.0")
- UR5-Fail train split ("apache-2.0")
- Mitrevski handle-grasp failures (Zenodo 4603347, "cc-by-4.0")
- CERTH SnapFit (Zenodo 1209203, "cc-by-4.0")

## HSR provenance (settled)

The "HSR" row in every result is **Handover Failure Detection (Thoduka, Hochgeschwender, Gall, Plöger 2024, Zenodo 10.5281/zenodo.10708763)**:
- **Fetch:** `experiments/goal04/extract_handover.py:7` (`ZB = "https://zenodo.org/records/10708763/files/"`) writes `runs/g4/handover/{train,val,test}.npz`.
- **Load:** `experiments/goal06/loop.py:54` loads those files; `loop.py:58` keeps `robot == "Toyota HSR"`.
- **System adapter:** `experiments/system/data.py:83` (`build_hsr`).

The 2021 placement dataset (Thoduka, Gall, Plöger, Zenodo 4578539) is a different dataset. It is used only in `experiments/system/hsr_place_eval.py`, descriptively.
- **HSR validation 41/65 at 0/24:** the system's validation split, 89 trials used to select and gate configs.
- **HSR sealed 40/65 at 1/24:** a different 89 trials, run once with judge authorisation. **Quote the sealed one.**

## Totals

**23,098 real recorded runs from 6 public datasets.**

How the 23,098 runs add up:
- REASSEMBLE: 149 recordings, which the checker scores as 4,586 action segments.
- Handover Failure Detection: 445 HSR + 144 Kinova trials.
- DROID: 9,772 episodes in the system labs + 11,812 in earlier project seals.
- CRIA: 600 episodes.
- UR5-Fail: 55 episodes (131 subtasks).
- Placement 2021: 121 trials.

## Never use

- The locked-test, C2 and Kinova exam results (not held out, or the gain came from operator behaviour).
- Any CRIA, UR5-Fail or placement number as detection performance.
- **Any simulation number without its caveat:** sim-to-real AUC **0.41**. The simulator does not transfer to real data.