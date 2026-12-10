# Independent badminton annotation research — Test 1, 2026-12-10

## Decision

There is no verified open dataset covering every required observable variable from
an arbitrary full match at native frame resolution, especially precision racket
contact, reliable four-player identity, dense instance segmentation, synchronized
3D shuttle speed and score adjudication. Do not equate a working end-to-end
inference system with an independent ground-truth dataset. The best practical
method is **source-bound human annotation and independent adjudication, assisted by
separate machine proposals**. A same-match human dataset can dramatically reduce
stroke annotation effort, but never supply edited-video timestamps without
alignment and direct checking.

This run is a singles-only annotation experiment, separate from the production
pipeline. It uses the user-supplied Test 1 only; it does not train any weight,
evaluate the application by its own outputs, modify production sessions, or
claim a full-match gold dataset without the required independent reviewers.

## Repositories and primary research

Research checkouts were made under a temporary directory outside either
worktree. Source, schema, sample annotations, environment/model configurations
and license files were inspected; arbitrary third-party project setup/training
was not run. Pin the revision; repository license does not automatically cover
model weights, training data, media or dependency licenses.

| Source, pinned revision | Actual evidence / useful capability | Limits and adoption decision |
|---|---|---|
| [BadmintonAI / COURTSIDE](https://github.com/jayclim/BadmintonAI), `5c356f05cde0ed90c75316c133e0aba495e5232b` | README, `docs/ADD_A_MATCH.md`, `docs/SCHEMA.md`, `docs/DATASETS.md`, `src/badminton/scoreboard.py` and stroke pipeline inspected. Human ShuttleSet strokes separated from pipeline strokes by provenance. Court projection; TrackNetV3, YOLO11x pose/ByteTrack, geometry and temporal hit candidates, shot classifier, scoreboard appearance/OCR. | Match-specific calibration, model-generated tracks and shots are not gold; their reported held-out numbers are not comparable to our edited video. Broadcast score updates lag events. Repository MIT; Ultralytics AGPL and weight terms separate; BST/TrackNet components have their own notices. No code or weight adoption into production. |
| [FineBadminton paper](https://arxiv.org/abs/2508.07554), [code/data examples](https://github.com/iLearn-Lab/MM25-FineBadminton), [project](https://ilearn-lab.github.io/MM25-FineBadminton/), `d3fd88b61ebadd8773774b4fa95ab27da4811cc1` | 120 singles matches, 3,215 rally clips, 33,325 strokes, 11 shot classes and 20 fine subtypes. Structural parsing uses shuttle tracks, detection and shot recognition, then semantic/tactical annotation; multiple reviewer stages. Actual repo example JSON includes hit/start/end frame, player, type/subtype, evaluation and explanatory text. | Semantic descriptions and decision quality are expert/subjective, not objective measurements. Repo contains benchmark/examples rather than a fully reproducible end-to-end manual annotation system and all weights. Apache-2.0 repo; dataset/video rights separate. Borrow annotation hierarchy and review process only. |
| [ShuttleSet paper](https://arxiv.org/abs/2306.04948), [CoachAI repository](https://github.com/wywyWang/CoachAI-Projects/tree/main/ShuttleSet), `45517f7d4cb936b03f3eabf939cc7959d39226fe` | Human stroke-level singles labels: 44 matches, 104 sets, 3,685 rallies, 36,492 strokes; 18 classes, player locations, hit/landing coordinates, score and outcome. **Exact match found**: `An_Se_Young_Ratchanok_Intanon_YONEX_Thailand_Open_2021_QuarterFinals`, 2 games, 75 rallies, 663 source table rows. Original BWF broadcast ID `gloiZ_gTJaE`. | Original broadcast clock differs from supplied highlights. Stroke location fields are ground/court annotations, not necessarily airborne shuttle image coordinates. Found one malformed nonmonotonic timestamp (game 1 rally 13); reject, preserve raw. Preserve external raw labels and row provenance. MIT repository license retained locally; media rights separate. |
| [ShuttleSet22](https://arxiv.org/abs/2306.15664) | Additional human stroke-level matches and tactical forecasting benchmarks. | Same restrictions; match-disjoint evaluation and annotation coverage, not a pixel-dense gold source for Test 1. |
| [BFMD repository](https://github.com/Ning-D/BFMD), [dataset](https://ning-d.github.io/BFMD-Dataset/), [CVSports paper](https://openaccess.thecvf.com/content/CVPR2026W/CVsports/papers/Ding_BFMD_A_Full-Match_Badminton_Dense_Dataset_for_Dense_Shot_Captioning_CVPRW_2026_paper.pdf), `c7c7e8e4c815085dda42746f16e07f1172503312` | 19 singles/doubles matches, >20 hours, reported 1,687 rallies and 16,751 hits; currently documented release subset 1,058 rallies/11,301 shots. Match/score/court/player/pose/shuttle/shot and caption tables; manual shot timelines and doubles hit data; TrackNet shuttle trajectories and other automatic layers. | Closest full-match organization, but mixed provenance and doubles shot-type gap. No clear code/data license in inspected checkout; do not import data, weights or code until clarified. No other video downloaded. |
| [TrackNetV3](https://github.com/qaz812345/TrackNetV3) | Temporal shuttle localization and visibility proposals, tiny-target modeling. | Detector predictions are not labels; public models may overlap with application training or exact footage. Check weight/dependency licenses and training membership before using as an independent proposer. Not run here. |
| [MonoTrack](https://arxiv.org/abs/2204.01899) / [CVPRW paper](https://openaccess.thecvf.com/content/CVPR2022W/CVSports/papers/Liu_MonoTrack_Shuttle_Trajectory_Reconstruction_From_Monocular_Badminton_Video_CVPRW_2022_paper.pdf) | Shotwise monocular trajectory recovery with court, pose, 2D tracks and physics-based optimization; useful separate estimate of 3D trajectory/drag. | Not directly measured 3D coordinates, speed or impact velocity; monocular ambiguity, blur and occlusion. To evaluate true speed use calibrated synchronized multi-view cameras/high-speed sensor, independent validation and uncertainty. |
| [MediaPipe Pose Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker), [BlazePose model card](https://developers.google.com/ml-kit/images/vision/pose-detection/pose_model_card.pdf), [repo license](https://github.com/google-ai-edge/mediapipe/blob/master/LICENSE) | Independent BlazePose GHUM Lite single-frame inference, 33 body landmarks and person segmentation mask. CPU feasible. Model card documents Apache-2.0 and estimated rather than measured depth. | Not badminton-trained, pose errors in small/occluded players, no racket or shuttle, no identity guarantee. Installed in isolated temporary venv; model bundle pinned to fp16 version 1/hash, not production. |
| [CVAT quality control](https://docs.cvat.ai/docs/manual/advanced/analytics-and-monitoring/auto-qa/) | Independent validation jobs, reviewed labels, automated QA, bounding/point/pose/mask annotation. | Self-hosted annotation tool useful for separate reviewers; software/data licensing reviewed before deploying. A tool does not make model prelabels or single agent checks gold. |

## Recommended production-quality annotation procedure

1. Freeze media bytes, decode actual PTS, native dimensions, source SHA and frame
   hashes. Detect editorial discontinuities, repeated images, alternate views,
   replays and occlusion. Do not assume edited footage represents a complete
   chronological match; obtain uncut media for full match duration/latency.
2. Annotator A builds court anchor geometry and source-visible format/roster
   episodes, then annotates actual player boxes, body masks, tracked IDs, joints
   (visibility separately), racket grip/head/endpoints and shuttle center/extent
   on every native frame. Use keyframe interpolation or independent proposal
   models solely to accelerate review, never interpolate over cuts, impacts,
   occlusion, identity/side change or other discontinuities. Every proposed
   frame has a review state and a source-bound image path.
3. Use time-local frame-by-frame slow playback (before/during/after) to mark
   actual hit intervals, shooter and receiving side, uncertainty, contact vs
   noncontact, service, shot trajectory, class/subclass and observed tactical
   geometry. Contact may occur between exposures; mark interval rather than
   inventing exact frame. Independently annotate floor/net/line faults, rally
   start/end, outcome and visible scoreboard state; score transitions are
   separate from point decisions. Use the published human taxonomy as prior
   only, map raw labels explicitly. Confirm score semantics in video.
4. A second independent annotator B labels without seeing A's final choices;
   compare point/joint tolerance, mask overlap, temporal intervals, class
   agreement and outcome. Expert resolves discrepancies, keeps still-ambiguous
   fields null, and records accepted/rejected evidence plus reviewer/version.
   Audit difficult strata and negatives, evaluate inter-annotator agreement.
5. Project **ground-supported** foot points through verified court homography
   (with calibration uncertainty) and derive distances, speeds, coverage,
   recovery, workload, zones, in/out only where observable. Never convert an
   elevated shuttle image trajectory into metres using the floor homography.
   Actual 3D shuttle/racket speed needs calibrated independent high-speed
   measurement; 2D px/s or explicitly model-based 3D estimates are different.
6. Tactics: label observable placement, player position, swing/footwork pattern,
   pressure situation (score/serve/rally context), optional expert decision
   quality and observable gestures. Do not infer a person's inner emotional
   state from posture or appearance. Expert subjective ratings have their own
   rubric and agreement, not fabricated numeric truth.
7. Freeze dataset release ID, artifact and model hashes; keep raw, review,
   accepted, rejected and evaluation layers separate. Split by original match
   and venue/camera, not frames or adjacent edited segments. The same Test 1
   used to design annotation method is **development/QA**, not an untouched
   final holdout. Future test recordings require their own independent labels.

## Reproducibility and licensing

Only the supplied Test 1 video was used; original already retained in the
production benchmark directory, verified against previous Drive receipt. No
second Drive recording or original BWF video was fetched. External stroke
tables privately retained with repo hash, original row/data and license; no
broadcast images or weights are published or committed. The independent pose
package was installed temporarily using `uv` and pinned; no production Python
environment or dependencies were modified. The run records the source SHA,
code receipts, model SHA, exact PTS, proposal thresholds and software versions.
Keep the generic engine sport-neutral; the Test 1 calibration/ROI, singles
identities and shot taxonomy live only in this standalone evaluation experiment.
