# Real robot datasets with post-step evidence: survey

Checked 2026-12-07 from public web pages only. Nothing downloaded. Licences were read on the dataset or record
page linked in each row. "unverified" means the page did not state it or I could not open the page.
No terms were accepted. Rows marked **gate** need a sign-in, a form or a click-through, and the user has to do
that step personally.

## What we need
After a step (insert, pick, place, handover), proof of whether it worked: a verify push, pull or wiggle with
force, a part-present sensor, a camera view of the part or fixture after release, or per-step success/failure
labels with sensing that continues after the step.

**Main finding:** none of the public real datasets found records a deliberate post-insertion verify action
(pull test, wiggle or tap). The nearest matches are:
(a) wrist F/T that keeps recording after the insert, plus per-episode or per-frame failure labels (CRIA, REASSEMBLE, WireFishing-M);
(b) before/after images per subtask with success labels (UR5-Fail);
(c) a dedicated view that checks the outcome (WireFishing-M `inner_view`, Mitrevski placement head camera).

Fit score: 0 = useless, 1 = weak (no failures, or no post-step sensing), 2 = useful, 3 = directly what we need.
Any download over 5 GB is marked **needs approval to fetch**.

## Table

| # | Dataset | Link | Licence (as stated) | Total size / smallest useful subset | Robot | Sensors | Labels | Post-step evidence | Fit |
|---|---|---|---|---|---|---|---|---|---|
| 1 | **CRIA** (contact-rich anomaly anticipation, 2026) | huggingface.co/datasets/Joringell/CRIA | CC BY 4.0 (HF card) | 11.7 GB total (**needs approval**); one task folder, e.g. `insert/insert_typec` (150+ episodes; parquet files are 130-490 KB each, videos not sized) | Franka FR3 | ATI Axia80 wrist F/T at 120 Hz, wrist cam + 2 side cams (RGB) | episode success/fail, frame-level anomaly, interaction onset; 600 insertion trajectories, 540 with anomalies (709 events); human demos plus pi0.5 rollouts | F/T and wrist video continue through and after the insert; failure outcomes labelled per episode | **3** |
| 2 | **UR5-Fail** (in Guardian OOD bundle, 2026) | huggingface.co/datasets/paulpacaud/Guardian-FailCoT-OOD-datasets | Apache 2.0 (card); bundled RoboFail split points back to its original terms | 1.07 GB bundle (UR5-Fail test + RoboFail + RoboVQA); UR5-Fail train split 246 MB (`paulpacaud/ur5fail_train_dataset`) | UR5, 3 cameras | RGB images only, no F/T | per-subtask success/fail from a real policy (3D-LOTUS++); 140 exec + 140 plan test samples, 400/200 train; fine-grained failure categories | **initial and final multi-view images for each subtask**, so there is a camera view after the step | **3** (vision side) |
| 3 | Thoduka, Gall, Plöger placement (successful/failed placements, 2021; corrected 2026-12-08, was listed as Mitrevski) | zenodo.org/records/4578538 | CC BY 4.0 | 8.1 GB total (**needs approval**); `place_action_test` 4.4 GB (60 anomalous + 7 OK); validation 366 MB (successes only) | Toyota HSR | wrist F/T, head RGB-D, joint states, rendered robot images | frame-level anomaly labels: book falls, shelf disturbed, occlusion, external collision | head camera sees the shelf after release; F/T through release | **3** |
| 4 | REASSEMBLE (have it) | researchdata.tuwien.ac.at/records/0ewrv-8cb44 | CC BY 4.0 (HF port card) | 54.8 GiB | Franka | wrist F/T, wrist + 2 ext cams, event cam, audio | per-segment success; 4,551 segments, 516 failed | F/T at segment end; no deliberate verify action | note only |
| 5 | Handover Failure Detection (have it) | zenodo.org/records/10708763 | not re-checked (already held) | 13.0 GB; sample training set 59.9 MB | (see our copy) | F/T + video | outcome, human and robot action classes | after handover | note only |
| 6 | DROID (have it) | droid-dataset.github.io | (held) | 1.7 TB | Franka | wrist + 2 ext cams, no F/T | success flag per episode | wrist view at the end | note only |
| 7 | **CERTH SnapFit force profiles** (SARAFun, 2018) | zenodo.org/records/1209203 | CC BY 4.0 | **3.4 MB** total | robot pushing a snap-fit part (arm not named on the page) | assembly-axis force only | success/fail per case; 60 robot + 50 human cases per snap type, 2 snap types | force profile through the snap; a direct "is it seated" signature | 2 |
| 8 | WireFishing-M (2025) | data.mendeley.com/datasets/64dsrcnhst/2 (subset); full set on Dropbox / Harvard Dataverse | CC BY 4.0 (Mendeley) | Mendeley subset (size not shown); full set unverified | Franka + Allegro hand | EE force/torque estimate, DIGIT tactile, 3 RGB views | insertion success/fail per trial (labelled from the outlet camera) | **`inner_view` camera at the pipe outlet checks the outcome** | 2 |
| 9 | REBOOT (bi-manual precision assembly, 2026) | nanayawoa.github.io/REBOOT, HF org REBOOT26 | CC BY 4.0 (project page) | 2,160 episodes; size unverified | Trossen WidowX AI bi-manual | 4 RGB-D (overhead, front, 2 wrist), proprioception; no F/T | failure phase + failure mode (misalignment, jamming, premature release); "connector fully seated" vs "jams" | wrist RGB-D through Engage(place) | 2 |
| 10 | COFFAIL (2026) | zenodo.org/records/18212316 | CC BY 4.0 | 14.1 GB (**needs approval**); per-skill zips 0.3-2.1 GB, e.g. Place-Cup anomalous 560 MB + successful 874 MB | bimanual arm (head + per-arm wrist cams) | RGB head + wrist, joint efforts (no F/T) | 79 successful / 48 anomalous episodes over 7 skills, with anomaly intervals and comments | wrist/head view after place/pick | 2 |
| 11 | FAILURE / FINO-Net (Inceoglu) | github.com/ardai/fino-net; mirror huggingface.co/datasets/jesbu1/fino-net-dataset | repo MIT; licence of the data files unclear; HF mirror is unofficial (marked MIT) | ~9.5 GB compressed / 20 GB (**needs approval**); HF mirror 10.2 GB | Baxter | head RGB-D + audio; **no F/T** (the paper lists F/T only as future work) | 229 base (82 OK / 147 fail) + 99 added; failure types annotated (RA-L 2024) | covers the post-manipulation phase (e.g. object falls after place) | 2 |
| 12 | AURSAD screwdriving | zenodo.org/records/4487072 | CC BY 4.0 | 12.8 GB (h5 6.4 GB + pkl duplicate; **needs approval**) | UR3e + OnRobot screwdriver | 134 robot signals at 100 Hz incl. TCP force | normal 1,420; damaged screw 221; extra component 183; missing screw 218; damaged thread 3 | loosening/pick motion recorded separately (label 5) | 2 |
| 13 | Mitrevski handle-grasp failures | zenodo.org/records/4603347 | CC BY 4.0 | **122 MB** | Toyota HSR | hand-cam images before reach and before grasp, trajectories, F/T (per awesome-list) | ground-truth grasp failure annotations | images are pre-grasp only, so no after view | 1 |
| 14 | RoboMIND failure_data | huggingface.co/datasets/x-humanoid-robomind/RoboMIND (`failure_data/`) | apache-2.0 tag; **gate** (contact-info form) | 12.3 TB total; `failure_data/` has about 100 task folders, size unverified | Franka, UR5e, AgileX, Tien Kung | multi-view RGB(-D), proprio; no F/T | ~5k real failures, each with a cause | end-of-episode views | 1-2 |
| 15 | ViFailback (CVPR 2026) | huggingface.co/datasets/sii-rhos-ai/ViFailback-Dataset | MIT | 513 GB (**needs approval**) | ALOHA dual-arm | RGB; no F/T | 5,202 trajectories (4,545 failed); 4 failure categories; 58k VQA | episode video | 1-2 |
| 16 | RoboFAC | huggingface.co/datasets/MINT-SJTU/RoboFAC-dataset | MIT | 25.8 GB (**needs approval**); mostly sim (8,960 sim vs 480 real failures) | ManiSkill sim + real arm | RGB video | 6 failure types, failure step located | video | 1 |
| 17 | REFLECT / RoboFail real | cs.columbia.edu/~liuzeyi/reflect_data/ | code MIT; data licence unverified | small (30 real failures); size unverified | UR5e | RGB-D (D415), audio, proprio | 30 real failures over 11 tasks, with taxonomy | RGB-D + audio after action (e.g. object dropped) | 1 |
| 18 | AgiBot World 2026 Theme 3 (RL) | huggingface.co/datasets/agibot-world/AgiBotWorld2026 | CC BY-NC-SA 4.0; **gate** (HF share-info + AgiBot privacy policy) | ~13.6 TB repo (per a third-party blog); shards ~30 GB (**needs approval**) | AgiBot G2 | 12-D EE wrench + joint effort in state, RGB | 1,369 failed rollouts; error-state, disturbance and intervention segments | wrench + video after subtasks | 2 (blocked by NC + gate + size) |
| 19 | AgiBot World Alpha/Beta | huggingface.co/datasets/agibot-world/AgiBotWorld-Beta | CC BY-NC-SA 4.0; **gate** | 8.5 TB / 43.8 TB | AgiBot G1 | RGB-D, tactile on some | "Failure recovery" key-frames, about 1% of episodes | none specific | 1 |
| 20 | RH20T | rh20t.github.io | mixed: scenes 1-5 CC BY-SA 4.0; scenes 6-10 CC BY-NC 4.0; faces/voices notice | 40 TB raw / ~5 TB RGB at 640x360; cfg1 tar 178 GB (**needs approval**); unofficial small LeRobot ports exist | Flexiv, UR5, Franka, Kuka (7 cfgs) | wrist 6-axis F/T 100 Hz, in-hand + 8-10 global RGB-D, audio, tactile (cfg7) | no per-step success labels seen on the page (unverified) | F/T after contact, but no outcome label | 1 |
| 21 | FMB | functional-manipulation-benchmark.github.io | CC BY 4.0 | 545 GB single-object; Assembly 1/2/3 = 86/77/70 GB (**needs approval**) | Franka | wrist F/T (3+3), 2 wrist + 2 side RGB-D | per-timestep primitive (grasp, insert...); expert successes only | wrist RGB-D + F/T after insert, but no failures | 1 |
| 22 | FurnitureBench | clvrai.github.io/furniture-bench | code MIT; dataset licence unverified | 1.18 TB raw; smallest: lamp/high 11 GB (**needs approval**) | Franka | wrist + front RGB(-D), joint torques (no F/T) | per-step skill-completion flags, part-assembled reward; successes only (collection errors noted in metadata) | AprilTag part poses after each skill | 1 |
| 23 | Stanford Kuka multimodal (OXE) | tensorflow.org/datasets/catalog/stanford_kuka_multimodal_dataset_converted_externally_to_rlds | OXE overall CC BY 4.0; subset licence unverified | 31.98 GiB (**needs approval**) | Kuka iiwa | EE forces (50x6 per step), contact flags, RGB-D | expert-policy peg insertion; no failure labels | F/T at insertion end | 1 |
| 24 | Wire-harness connector install (ERF2025) | kaggle.com/datasets/andreaskernbach/automotive-wire-harness-connector-installation | Apache 2.0; **gate** (Kaggle account + Kaggle ToS) | 159 MB | UR5e + Robotiq | TCP force xyz, cartesian pose | insertion / pickup / unplug runs; no success labels seen | unplug runs after insert (pull-out force) | 1 |
| 25 | NIST peg-in-hole (RRBC) | nist.gov/el/intelligent-systems-division-73500/peg-hole-data | NIST data terms (nist.gov/open/license); not re-read | a few xlsx files (small) | 6-DOF cobot | none (positions only) | Pass/Fail per hole (pass = fully inserted at under 17 N) | outcome only, no time series | 1 |
| 26 | NIST ATB board resources | nist.gov (Assembly Performance Metrics) | NIST | CAD/protocols only | n/a | n/a | n/a | n/a; no public recordings found | 0 |
| 27 | Galaxea Open-World | huggingface.co/datasets/OpenGalaxea/Galaxea-Open-World-Dataset | CC BY-NC-SA 4.0; **gate** (personal-info form) | 2.87 TB; per-task tarballs | Galaxea R1 Lite | RGB stereo + wrist, IMU; no F/T | subtask + quality index | none | 0-1 |
| 28 | BridgeData V2 / BridgeDataV2-Fail | huggingface.co/datasets/paulpacaud/bdv2fail_val_dataset | Apache 2.0 (Fail split) | val split 186 MB | WidowX | RGB; no F/T | failures created by **offline perturbation** (relabelled instructions, not real failures) | start/end images | 1 |
| 29 | ContactDB | contactdb.cc.gatech.edu | contact maps non-commercial; IEEE DataPort copy CC BY with login | 11.5 GB+ | none (human grasps, thermal) | thermal + RGB-D | none | n/a | 0 |
| 30 | AHA / FailGen | github.com/NVlabs/AHA | data not released (simulation) | n/a | sim | n/a | sim failures | n/a | 0 |
| 31 | Fail2Progress | proceedings.mlr.press/v305/huang25d.html | no dataset release found | n/a | real mobile manipulator in paper; generated data is simulated | n/a | n/a | n/a | 0 |
| 32 | LIBERO ("real") | libero-project.github.io | CC BY 4.0 / Apache 2.0 (ports) | ~2-35 GB | sim Franka | no real portion found | n/a | n/a | 0 |
| 33 | Intrinsic AI for Industry Challenge (cable/SFP insertion) | intrinsic.ai/events/ai-for-industry-challenge; community HF ports | per-port Apache 2.0 | small | UR5e **in Gazebo sim** | wrench in sim | n/a | n/a | 0 (sim) |
| 34 | InsertionNet, SeqGrasp, "Sophia", ManiSkill-real | searched | no public real dataset found | n/a | n/a | n/a | n/a | n/a | 0 |

## Notes per dataset (short)
- **CRIA**: the best real match. It has insertion (NI connector, 2 plug types, USB-C) with wrist F/T at 120 Hz, a wrist
  camera, and real policy rollouts (pi0.5), not only teleop. `episode_label` gives the outcome; `frame_label` marks
  anomalous frames. The card says an anomaly does not mean the episode failed, so use `episode_label` as the
  ground truth. F/T is stored as chunked arrays (`wrench_raw_chunk`), so it needs unpacking. Not checked: whether
  episodes keep recording after release, or end at seat.
- **UR5-Fail**: the only set built around the after-step view. Each subtask has a start image and an end image
  from 3 views, labelled success/fail on autonomous rollouts. It is image-only. It fits the "camera view of
  part/fixture after release" check exactly.
- **Thoduka et al. placement** (listed earlier as Mitrevski): F/T plus a head camera on a real HSR. The failures are post-release events (object
  falls, neighbours disturbed), which matches our "is the part still there after release" question. Only the test
  split has failures.
- **SnapFit (CERTH)**: tiny. It is force along the push axis until the part snaps or fails, a clean test of whether
  our force-signature check can tell seated from not seated. The page does not say which robot or sensor was used.
- **WireFishing-M**: the pipe-outlet `inner_view` camera works as a part-present sensor, and the success label is
  derived from it. The task is deformable cable insertion, not rigid seating.
- **REBOOT**: has the right failure modes (jam partway, misalignment, premature release) at the right phase
  (Engage), but no F/T. Size and the exact HF repo were not checked; the page only links the HF org.
- **FAILURE (FINO-Net)**: the task asked about F/T, but this dataset has none. It is RGB-D + audio only, and the
  licence of the data files is unclear. Treat it as unclear until the authors' terms are found.
- **AgiBot World 2026 Theme 3**: has real failed rollouts, error segments and wrench, but it is non-commercial,
  gated and multi-TB. Only worth it if the user accepts the gate personally.
- **RH20T / FMB / FurnitureBench / Stanford Kuka**: these have F/T or per-step flags but almost no labelled
  failures, so they are only useful as "known-good" negatives.

## Ranked shortlist: try these first

1. **CRIA, one insertion task.** Fetch `insert/insert_typec/meta/*` (under 1 MB, includes `annotation.json` and
   `episodes.jsonl` with labels), then `insert/insert_typec/data/chunk-000/*.parquet` (~150 files of 130-490 KB,
   so tens of MB, with F/T). Add `videos/wrist/` only if the vision check is needed. Licence: CC BY 4.0, no gate.
   Check first: success/fail counts in `episodes.jsonl`, and whether F/T continues after the end of the insert.
2. **UR5-Fail via `paulpacaud/Guardian-FailCoT-OOD-datasets`** (1.07 GB total, Apache 2.0, no gate). Fetch the
   `metadata_execution` config for split `ur5fail_test` plus its `records.tar.gz`. It gives before/after
   multi-view images with per-subtask success labels on real policy rollouts. Do not redistribute the bundled
   RoboFail split; its terms point back to the original project.
3. **Thoduka et al. placement, `place_action_test.tar.gz`** (4.4 GB, CC BY 4.0, no gate): 60 anomalous + 7 successful
   real placements with wrist F/T, a head RGB-D view after release, and frame-level anomaly labels.
   Also fetch **CERTH SnapFit** (3.4 MB, CC BY 4.0) alongside it. It costs nothing and directly tests a
   force-only seated/not-seated check.

Over 5 GB, approval needed before any fetch: full CRIA (11.7 GB), Mitrevski full (8.1 GB), COFFAIL (14.1 GB),
FAILURE (~10 GB), AURSAD (12.8 GB), and every TB-scale set.
Gated or click-through sets, which the user must open personally: RoboMIND, AgiBot World, Galaxea, Kaggle.
