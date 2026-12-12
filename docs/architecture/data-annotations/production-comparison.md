# Test 1 — measured current-production comparison (2026-12-10)

This is the follow-up to the initial independent annotation pilot. The full
current main application VOD path has now executed on the exact same source
video, with a fresh isolated session and no annotation inputs. The result is
a **measured baseline**, not a fully independently adjudicated golden dataset.

## Follow-up: iteration 2 (2026-12-11)

The historical baseline below was left intact and paired with a new
17,268-frame normal backend inference run on the same Test 1 video and frozen
reference. The opt-in challenger used the same model files. It improved
reviewed contact F1 by 19.9 percentage points and reviewed rally IoU by
39.8 points; shot recognition and accepted scoring are still unresolved.
Read the [new measured comparison](measured-matrix.md) and the
[engineering and artifact record](../vision-pipeline/test1-tuning-iteration-2.md).
The default production configuration was not changed.

## Identity and execution

- Main production pin and Data-annotations base:
  `b0446e9bb0607d1c2deb241d4ff7fe2c8b9dc1b9`.
  No tracked production engine, sport, profiles or model-manifest files changed.
- Source: `Test1_Full_rev.mp4`, SHA-256
  `877c6d39d34ccfb302865ed44f7e08949b0f72be2833f71777066f837e6b8bd6`.
  1920×1080, 30 fps, 17,268 frames, 575.6 s.
- Reference: `artifacts/benchmarking/test1-ground-truth-20261210/`.
  Annotation file hashes were frozen before inference; checked again after
  evaluation. Reference independence and review status are unchanged.
- Production entry point: `SessionRunner._ensure_media()` then
  `SessionRunner._analyse()` (same production upload VOD path, including
  warm start, source/canonical proxy, sequential perception, temporal ingest,
  tracking, rule/event ledger, flush). A fresh private SQLite/session/media
  store and private copy of the required registry artifacts are used.
- The production checkout's configured profile is `gpu-rtx4000`; both actual
  CUDA arithmetic checks failed with error 804 (loaded module 580.178.04,
  installed driver 580.196.07, NVML mismatch). Therefore this run uses the
  existing unmodified supported **cpu-dev** profile. It is not a measurement
  of the deployed GPU profile and should not be extrapolated to it.
- Actual backends: TrackNetV3 torch-cpu fp32, RF-DETR Nano ONNX CPU, RTMPose-M
  ONNX CPU, RapidOCR 3.10.0 package ONNX CPU, OpenCV racket geometry,
  court-player episodes tracking, contact fusion v2 and rule stroke classifier.
  See inference.json for complete actual runtime/model receipts, effective
  profile, component graph and artifact identities. No degraded loader reported.
- Completed status `analysed`, frontier 17,267, all 17,268 frames. Full decoded
  source/proxy PTS were independently verified rationally, in order, with no
  fitted shift. All 288 sequential perception packets were validated through
  the application's strict diagnostic decoder.
- Runtime: 2,344.64 seconds (39 min 4.6 s), 7.36 analysed fps;
  process kernel high-water RSS observed 2,471,752 KiB (about 2.36 GiB).
  Offline CPU wall time only, not live capture-to-decision latency.

## Measured matrix — actual baseline

| Component | Result | Population and scope |
|---|---|---|
| Court geometry | Mean 4.84 native px corner error | 4 corners, single review frame 1200 |
| Court coverage | 16,941 / 16,984 independent pixel-match proposals | Diagnostic agreement, not dense human gold |
| Player boxes | IoU 0.967 far, 0.897 near | 2 directly reviewed approximate boxes |
| Pose | 17/23 visible joints within 10 native px | One frame; current-frame RTMPose outputs |
| Shuttle localization | 42/44 within 10 native px; mean error 2.59 px on 42 observed | Directly reviewed visible positives, 3 ambiguous excluded; no false-positive denominator outside reviewed observations |
| Racket | No head estimate at reviewed far-racket anchor | Single visible anchor, not dense racket recall |
| Contact candidates | ±3 frames: 10 TP, 6 FP, 3 FN; P 62.5%, R 76.9%, F1 69.0% | Full reviewed rally 831–1251 inclusive, 13 source impact intervals |
| Physical-evidence-supported impacts | 0 of 13 matched, 0 emitted | All live contact events are candidate activity events with insufficient physical evidence |
| Shot family | 0/10 matched contacts correctly classified; all 364 full-video strokes unknown | No resolved family; not a selective accuracy of 0% on resolved predictions |
| Geometric-side attribution (exploratory) | 4/4 resolved side hypotheses match; 4/10 matched contacts resolved | Within reviewed rally only; side is not physical named identity |
| Rally segmentation | 2 predicted segments for one reviewed rally; best IoU 0.442 | Predicted 891–1023 and 1066–1251; reference 831–1251 |
| Point credit | 0 accepted points, 0 resolved winners among 47 rally ends | Reviewed rally winner An Se Young; no matched accepted point; no full-match true-winner denominator |
| Displayed score | 241/241 exact named reads at appearance-propagated stable reference frames | Conditional OCR comparison, not exhaustive source-score accuracy |
| Score state coverage | 34/56 source representative appearance clusters recovered | Diagnostic propagated cluster agreement; missed reviewed 0:1 → 1:1 update |
| Stable broadcast score | 212/212 eligible confirmed display reads exact; 0 named-slot mappings | 215 broadcast_score events, 3 in unlabelled/unstable source moments |
| External human shot anchors | 234/362 within ±10 frames, 64.6% anchor recall | Approximate edited-source mapping; unmatched predictions are not false positives |
| Movement | 4,702/17,799 uniquely matched current detected sides; mean proxy disagreement 0.68 m | Independent model-to-model ground projection agreement, *not* measured speed truth |
| Dense segmentation, identity HOTA/IDF1, physical 3D shuttle/player speed, full-match rally/score and tactical accuracy | N/A | Missing corresponding independently adjudicated reference or output contract |

Full-video outputs: 364 contacts, 364 strokes, 47 rally_end, 215
broadcast_score, 0 point. All 364 contact events are event-ledger confirmed
but their physical impact reliability is **insufficient**. All 364 have
impact reason `observation_provenance_unknown`. The accepted scoring state
remains 0:0 with zero credited rallies; that is not the observed match score.

## Diagnosis and next falsifiable stage

The manually reviewed shuttle sample gives a useful first boundary: raw
TrackNetV3 image localization is strong in this limited window, and
court/players/pose agree at frame 1200. The cpu-dev profile did not request
the optional shuttle-association provider, so its packet `sa` field was absent
on all 17,268 frames. Contact fusion emits candidate events, but its physical
evidence gate in `events/contact_evidence.py` receives unknown observation
provenance. For example, the contact at frame 1203 is in the reviewed interval
1202–1203 with visible shuttle redirect, but the input has null observation and
association statuses, no observed racket and insufficient trajectory/impact
evidence. This occurs before reliable stroke classification or score credit.
Do not relax the physical evidence gate or force a player/shot/score to make
the result look good. The next controlled experiment is a separately frozen
profile/provider comparison with verified typed observed shuttle association,
after reviewing competing-peak failures and maintaining camera barriers.
Evaluate against the same frozen pilot then independently adjudicated
additional clips; do not promote Test 1 tuning to a held-out result.

## Reproducibility and artifacts

Run root (private local ignored evidence):
`artifacts/benchmarking/test1-production-comparison-20261210T061455Z/`.

- `preflight.json`, `inference.json`, `execution.log`,
  `cuda-arithmetic-check.txt`, `profile-limit.txt` — actual run identity and
  settings, actual provider loading, state, analytics and limitations.
- `annotation-freeze.sha256`, `metric-protocol.json`,
  `metric-protocol.sha256` — fixed reference digests and predeclared primary
  metric scope. Geometric-side and score-cluster diagnostics are separately
  exploratory. No label changes were made after inference.
- `runtime/`, `events-all.jsonl`, `events-current.jsonl`, `trace/` —
  original normal production outputs, full event lineage and timing.
- **`final-evaluation/measured-matrix.md`, `measured-matrix.csv`,
  `matrix.json`** — full actual results, all tolerance-specific comparisons,
  per-class confusion and matched/unmatched support, coverage, exact metrics
  and explicit unsupported/unobservable populations.
- `final-evaluation/timebase-validation.json`,
  `actual-contact-stroke-predictions.json`,
  `broadcast-score-events-comparison.json`, `shuttle-samples.json`,
  `ocr-readings.json`, `movement-agreement-rows.json` — machine-readable
  evidence. Source-reviewed points are green, pipeline orange in
  `court-player-racket-1200.jpg` and 44 shuttle overlays.
- `prefix-evaluation/` is the explicitly partial earlier snapshot (2,400
  committed frames); not the full run. `resource-samples.jsonl`,
  `comparison-unit-tests.log` (13 passed) and SHA receipts are preserved.

Run and evaluation entry points:
`evaluation/annotations/run_production.py`,
`compare_production.py`, `report_comparison.py`.
No production implementation, model assets or sessions changed during this run;
the annotation and comparison work was authored on Data-annotations for publication.
