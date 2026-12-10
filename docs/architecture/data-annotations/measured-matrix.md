# Test 1: current production pipeline vs independent annotation pilot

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
