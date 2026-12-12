# Test 1 — measured evaluation results

## Iteration 2 — fresh full-video backend comparison (2026-12-11)

**Result:** substantial progress on contact timing and rally continuity, modest
improvement in visible score coverage, and no reliable shot classifier or
point scorer yet. This development-only candidate was **not** promoted.

Both runs used the same immutable Test 1 source and byte-identical canonical
media and model artifacts. The candidate ran through the normal upload/VOD
backend in a new isolated CPU session, with no labels available to inference.
All 17,268 frames were processed; all 17,268 rational source timestamps aligned
exactly. The source-only audit found no basis to modify the frozen annotations
or scoring rules. The deployed default and all prior evidence were retained.

- **Incumbent:** archived unmodified `cpu-dev` run at
  `b0446e9bb0607d1c2deb241d4ff7fe2c8b9dc1b9`, 39m 04.6s at 7.36 fps.
- **Challenger:** development patch on
  `7346c5af8cacfb3c17517a4dc344221958fc83ab` (base, not a published candidate SHA),
  opt-in profile `experimental-test1-iteration2-full-v1`, 58m 33.6s at 4.91 fps,
  no degraded stage reported. The profile SHA-256 is
  `e5c0089f4df0bca2f91bcb61d96d3f4ddcd4670085aa4f58f86778c5c7240b5f`;
  the run receipt has exact per-file and runner digests. This is offline CPU,
  not live or GPU throughput; both GPUs still fail CUDA arithmetic, error 804.

| Component | Metric | Frozen incumbent | Fresh challenger | Scope |
|---|---|---:|---:|---|
| Media | Analysed canonical frames | 17268/17268 | 17268/17268 | Complete backend run |
| Media | Exactly aligned source timestamps | 17268/17268 | 17268/17268 | All source/proxy frames; rational PTS |
| Runtime | Execution time (seconds) | 2344.6 | 3513.6 | Offline CPU with trace; not live latency |
| Runtime | Throughput (frames/s) | 7.36 | 4.91 | Same video, actual CPU execution |
| Court | Mean corner error (native px) | 4.84 | 4.84 | Four corners in one reviewed frame |
| Court | Valid vs independent court proposals | 16941/16984 | 16941/16984 | Conditional diagnostic, not dense gold |
| Court | Valid court frames | 16941/17268 | 16941/17268 | Coverage, not accuracy |
| Player | Far player box IoU | 96.7% | 96.7% | One reviewed frame |
| Player | Near player box IoU | 89.7% | 89.7% | One reviewed frame |
| Player | Fresh detector frames | 4294/17268 | 14241/17268 | Coverage; not detection accuracy |
| Pose | Visible joints within 10 native px | 17/23 | 17/23 | 23 reviewed joints in one frame |
| Pose | Fresh pose frames | 4277/17268 | 4876/17268 | Coverage; not pose accuracy |
| Racket | Far racket head at frame 1200 | Not detected | Not detected | One approximate reviewed head; dense accuracy N/A |
| Racket | Current racket observations | 4084/17268 | 4669/17268 | Coverage; not verified racket contacts |
| Shuttle | Raw localization within 10 native px | 95.5% | 95.5% | 44 visible reviewed frames; 3 ambiguous excluded |
| Shuttle | Mean raw localization error (px) | 2.59 | 2.59 | Conditional on observed visible reviewed positions |
| Shuttle | Raw detection coverage | 11723/17268 | 11723/17268 | Presence of model output, not dense recall |
| Shuttle | Selected association within 10 native px | N/A | 95.5% | Same 44 points; not physical identity |
| Shuttle | Current associated observations | 0/17268 | 11622/17268 | Coverage; association may be unavailable |
| Movement | Comparable foot-projection rows | 4702/17799 | 16620/17799 | Model-to-model diagnostic only |
| Movement | Mean foot-projection disagreement (m) | 0.68 | 0.67 | Not physical ground truth or speed |
| Contact | All live candidate contact events | 364 | 382 | Unreviewed full-video events cannot be called false |
| Contact | TP / FP / FN (±3 frames) | 10 / 6 / 3 | 12 / 2 / 1 | 13 directly reviewed impacts in one rally |
| Contact | Precision (±3 frames) | 62.5% | 85.7% | One reviewed rally |
| Contact | Recall (±3 frames) | 76.9% | 92.3% | One reviewed rally |
| Contact | F1 (±3 frames) | 69.0% | 88.9% | One reviewed rally |
| Impact | Physically supported TP / FP / FN | 0 / 0 / 13 | 5 / 0 / 8 | Probable or confirmed; same 13 references |
| Hitter | Joint timing + geometric side | 4/13 | 11/13 | Side hypothesis only, not named identity |
| Hitter | Named hitter accuracy | N/A (no binding) | N/A (no binding) | No independent episode/name binding |
| Shot class | Correct on matched known families | 0/10 | 1/12 | Unknowns are not correct |
| Shot class | Resolved on matched known families | 0/10 | 4/12 | Coverage, not accuracy |
| Shot class | Joint timing + correct family | 0/13 | 1/13 | All independently reviewed known families |
| Shot class | Unknown stroke events | 364 | 265 | Explicit abstentions; full video |
| Rally | Best reviewed rally IoU | 44.2% | 84.0% | One reference interval: 831–1251 |
| Rally | Overlapping predicted rally intervals | 891–1023; 1066–1251 | 891–1260 | Inclusive canonical frame numbers |
| Contact | Matched approximate external anchors | 234/362 | 267/362 | ±10 frames, not exhaustive negatives |
| OCR | Exact direct representative reads | N/A | 1/1 | Only exact-frame observations; N/A if none |
| OCR | Exact eligible propagated reads | 241/241 | 490/490 | Conditional on emitted reads, not full score accuracy |
| OCR | Recovered appearance clusters | 34/56 | 38/56 | Same 56 reviewed clusters |
| OCR | Distinct displayed score states | 32/39 | 33/39 | Supplemental: unique (game, score pair) |
| OCR | Reviewed rally post-score seen | No | No | Not evidence of an accepted point |
| Score | Visible broadcast-score events | 215 | 473 | May repeat or omit states; not accepted points |
| Score | Rally winner slots assigned | 0 | 0 | Requires supported slot binding |
| Score | Accepted points | 0 | 0 | No full-match accepted-score denominator |
| Dense evaluation | Identity / masks / physical speed / live latency | N/A | N/A | Insufficient independent reference |

### How to read these changes

- **Contact:** in the single exhaustively reviewed rally, timing went from
  10 true / 6 false / 3 missed to 12 true / 2 false / 1 missed, a 19.9 percentage-point
  gain in F1. The guard removed the false f939 apex that hid the f945–946 shot;
  f894 matches the f895–897 reference by tolerance, not exact physical
  confirmation. The serve at f831–833 is still retracted; f997 (airborne apex)
  and f1251 (floor hit) remain false timing candidates. Five reviewed matches
  had **probable** physical impact, none confirmed and no reviewed probable FP.
- **Rally:** source-observed exit/reentry bridged the 41-frame visibility gap.
  The new f891–1260 interval still starts 60 frames late and ends 9 frames late.
  This is not whole-match segmentation accuracy.
- **Shot family:** only 1/12 matched known families is correct; three are
  wrong and eight are unknown. Within the 13-hit reference, joint correct
  timing and family is 1/13. An early-launch test corrected the f945 smash in
  shadow only; it lacked an independent drop control and is not in this matrix.
- **Score:** approximately 67.9% of appearance clusters were recovered
  (38/56 vs. 60.7%). Exact counts such as 490/490 are conditional on eligible
  emitted reads, not end-to-end score accuracy. The brief 1:1 state after
  this rally is still missed; the footage edits to 1:3 and supplies no evidence
  for an accepted point or bound rally winner. Zero accepted points is an
  outcome abstention, not a score error rate.
- **Perception:** sampled court, player box, pose and raw shuttle quality
  did not change. Fresh player/racket/pose outputs and associated shuttle
  coverage are distinct from accuracy. The far racket still fails at f1200,
  where the existing edge detector cannot find the blurred head; a near-player
  jersey contour passes its geometry gates. No validated speed, identity or
  segmentation improvement is claimed.

Earlier iteration-1 measurements are
[kept separately](../vision-pipeline/test1-tuning-iteration-1.md). Its best
contact arm reached 84.6% F1 in replay and a fresh prefix; the new full run
reaches 88.9%. A different cached prefix arm reached 85.7% rally IoU;
iteration 2 does not surpass that isolated result in the fresh full run.
Neither isolated iteration-1 arm is a substitute for the complete incumbent
in the paired table. See the
[paired CSV](measured-matrix-iteration2.csv),
[updated Word report](02_Test1_Evaluation_Matrix_Results.docx) and
[frame-level investigation and evidence paths](../vision-pipeline/test1-tuning-iteration-2.md).

## Original archived Test 1 baseline (2026-12-10)

**Run status:** analysed. **Code:** `b0446e9bb0607d1c2deb241d4ff7fe2c8b9dc1b9`. **Profile:** `cpu-dev`. **Analysed:** 17268 frames.
This is a real evaluation against frozen source-bound single-review evidence and separate external alignment diagnostics; **not a certified full-match gold benchmark**. No annotation was provided to inference.

| Component | Reference population | Measured result | Evidence limit |
|---|---|---|---|
| Source/canonical identity | exact rational PTS / complete source frames | 17268 | verified source/proxy media; no time offset fitted |
| Court geometry | 4 reviewed native-image corners | 4.84 px mean error | single-frame approximate visual reference |
| Court coverage | independent anchor pixel-match proposals | 16941/16984 | diagnostic agreement, not fully reviewed court truth |
| Player detection | reviewed two boxes at frame 1200 | far: IoU 0.967, near: IoU 0.897 | exact current detection freshness separately recorded |
| Pose | 23 manually visible COCO joints in one frame | 17/23 within 10 px | single-frame sample only |
| Player segmentation | no production instance mask in packet | N/A | not a measured failure rate |
| Shuttle localization | 44 directly reviewed visible positives | 42/44 within 10 px; mean 2.59 px | 3 ambiguous excluded; no unreviewed negatives |
| Shuttle association | current observed association frames | 0 | association unavailable in this profile if no results; not localization recall |
| Racket localization | far racket head at reviewed frame 1200 | not detected | raw current ellipse only; no dense racket truth |
| Contact timing | 13 reviewed impacts, ±3 frames | 10 TP, 6 FP, 3 FN; F1 69.0% | kinematic candidate event evaluation; physical confirmed separately |
| Shot class | known native12 families of matched contacts ±3 frames | 0/10 correct; 0 resolved | unknown is an abstention and not correct |
| Named hitter | independent named episode mapping | N/A | no roster binding; track/slot not person identity |
| Rally boundary | one fully reviewed active interval | best IoU 44.2%; 2 overlaps | last contact and terminal floor touch separate |
| Point outcome | reviewed rally; predicted overlapping rally point events | 0 | named winner/point evaluation unavailable if no binding; no invented score |
| Scoreboard OCR | direct representative frames with emitted reading | 0/0 | no overlap is N/A, not 0% accuracy |
| Scoreboard OCR diagnostic | emitted reads at appearance-propagated stable frames | 241/241; 100.0% | not independently adjudicated per-frame labels |
| Score state coverage | reviewed representative appearance clusters | 34/56 | correct read within independently propagated cluster; not score transition accuracy |
| Reviewed rally score update | source-visible 0:1 → 1:1 interval | False | raw named score read within source interval plus one configured sampling period; not accepted point |
| External human stroke anchors | approximate timed anchors, ±10 frames | 234/362; recall 64.6% | external alignment diagnostic; unmatched predictions not false positives |
| Movement proxy agreement | unique current person detection vs independent model pose-foot proposal | 4702/17799; 0.68 m mean | not actual physical speed or verified body ground point |
| True shuttle/player 3D speed | no calibrated independent 3D or speed truth | N/A | cannot measure from this pilot |
| Offline end-to-end runtime | 17268 processed frames | 7.36 fps; 2344.64 s | CPU-dev only, not real-time capture latency |

## Contact timing: reviewed rally (13 impacts)

| Tolerance (frames) | TP | FP | FN | Precision | Recall | F1 | Matched mean error (frames) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 9 | 7 | 4 | 56.2% | 69.2% | 62.1% | 0.00 |
| 1 | 10 | 6 | 3 | 62.5% | 76.9% | 69.0% | 0.10 |
| 3 | 10 | 6 | 3 | 62.5% | 76.9% | 69.0% | 0.10 |
| 6 | 11 | 5 | 2 | 68.8% | 84.6% | 75.9% | 0.64 |
| 10 | 11 | 5 | 2 | 68.8% | 84.6% | 75.9% | 0.64 |

## Shot family at ±3 frames

| Native family | Reviewed support | Predicted | Correct | End-to-end recall | F1 |
|---|---:|---:|---:|---:|---:|
| block | 1 | 0 | 0 | 0.0% | 0.0% |
| drop | 3 | 0 | 0 | 0.0% | 0.0% |
| lift | 3 | 0 | 0 | 0.0% | 0.0% |
| long_serve | 1 | 0 | 0 | 0.0% | 0.0% |
| net_shot | 3 | 0 | 0 | 0.0% | 0.0% |
| push | 1 | 0 | 0 | 0.0% | 0.0% |
| smash | 1 | 0 | 0 | 0.0% | 0.0% |

## Direct contact matches (±3 frames)

| Shot no. | Reviewed interval | Reference family | Pipeline frame | Prediction | Error frames | Physical status |
|---:|---|---|---:|---|---:|---|
| 1 | [831, 833] | long_serve | — | missed | — | — |
| 2 | [895, 897] | drop | — | missed | — | — |
| 3 | [917, 920] | lift | 917 | unknown | 0 | insufficient |
| 4 | [945, 946] | smash | — | missed | — | — |
| 5 | [959, 962] | block | 961 | unknown | 0 | insufficient |
| 6 | [986, 988] | net_shot | 987 | unknown | 0 | insufficient |
| 7 | [1016, 1018] | lift | 1015 | unknown | 1 | insufficient |
| 8 | [1071, 1073] | drop | 1071 | unknown | 0 | insufficient |
| 9 | [1094, 1095] | net_shot | 1095 | unknown | 0 | insufficient |
| 10 | [1129, 1131] | lift | 1129 | unknown | 0 | insufficient |
| 11 | [1175, 1176] | drop | 1175 | unknown | 0 | insufficient |
| 12 | [1202, 1203] | net_shot | 1203 | unknown | 0 | insufficient |
| 13 | [1231, 1232] | push | 1231 | unknown | 0 | insufficient |

Physical-evidence-supported contacts at ±3 frames: 0/13, 0 predicted, F1 0.0%. Event status "confirmed" alone does not imply physical impact support.

Exploratory geometric-side attribution (not named identity): 4/4 resolved side hypotheses match; 10 matched impacts.

## Full/prefix coverage and evidence

| Measure | Count |
|---|---:|
| frames | 17268 |
| valid_court | 16941 |
| detector_frame | 4294 |
| any_person | 16979 |
| two_or_more_people | 16958 |
| current_pose_frame | 4277 |
| raw_shuttle_frame | 11723 |
| association_result_frame | 0 |
| selected_observed_association_frame | 0 |
| racket_current_frame | 4084 |
| independent_court_template_matches | 16984 |
| pipeline_valid_on_independent_template_matches | 16941 |
| contacts_total | 364 |
| contact_status_counts | {'confirmed': 364} |
| physical_contact_status_counts | {'insufficient': 364} |
| impact_reason_counts | {'observation_provenance_unknown': 364} |
| stroke_class_counts | {'unknown': 364} |
| raw_actor_binding_present | 0 |
| rally_end_count | 47 |
| rally_winner_slots_present | 0 |
| accepted_point_count | 0 |
| broadcast_score_events | 215 |

## Runtime trace

| Stage | Spans | Mean ms | p95 ms |
|---|---:|---:|---:|
| analysis | 1 | 2342582.57 | 2342582.57 |
| component_initialization | 1 | 6120.62 | 6120.62 |
| contact_candidates | 290 | 13.29 | 24.98 |
| court_and_camera | 288 | 397.42 | 676.14 |
| decode | 288 | 102.99 | 120.16 |
| media_preparation | 1 | 1224.14 | 1224.14 |
| ocr | 288 | 400.59 | 539.70 |
| perception | 288 | 7536.71 | 8708.93 |
| perception_persistence | 288 | 4.50 | 5.20 |
| player_detector | 4294 | 83.09 | 110.26 |
| players | 288 | 2593.43 | 3581.83 |
| pose | 4277 | 63.25 | 70.55 |
| racket | 16979 | 5.96 | 28.87 |
| rally_outcome | 47 | 1.97 | 3.47 |
| shuttle | 288 | 3936.12 | 4343.97 |
| shuttle_forward | 2319 | 442.15 | 494.71 |
| shuttle_preprocess | 288 | 258.48 | 412.39 |
| stroke_classification | 380 | 0.04 | 0.05 |
| temporal_ingest | 288 | 161.01 | 285.78 |
| track_persistence_and_transport | 289 | 13.93 | 17.00 |
| tracking | 4294 | 0.60 | 0.69 |
| warm_start | 1 | 27690.71 | 27690.71 |

Nested spans overlap; the elapsed time is the actual host wall time, not a sum of all stages.

## Not evaluable with this annotation pilot

- **identity_IDF1_HOTA:** no dense independent physical identity labels.
- **segmentation:** no production segmentation mask in packet schema and only single approximate source polygon.
- **racket_dense:** one reviewed head sample.
- **physical_shuttle_speed:** monocular 30 fps no calibrated physical trajectory.
- **player_speed:** independent speed proxies, not physical reference.
- **full_match_rally_precision_recall:** not exhaustive reviewed boundaries.
- **full_match_point_score:** edited source with omitted rallies and no adjudicated points.
- **tactical_accuracy:** no dense independent adjudicated tactical labels.
- **live_latency:** offline CPU VOD run, no physical capture clock.

## First downstream failure

In this CPU profile, TrackNetV3 produces accurate raw visible shuttle locations in the reviewed window. The selected association provider does not emit typed evidence. Current contact candidates therefore retain insufficient physical impact evidence (see the event payloads), which flows into unknown shot classifications and fragmented rallies. No acceptance of a point is manufactured from a visible broadcast score. Treat these as measured profile-specific observations, not a conclusion about untested CUDA performance.
See matrix.json for all tolerance matches, per-class confusion, exact evidence, the event export, and source-frame visual overlays.
