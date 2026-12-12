# Test 1 vision tuning — iteration 1 (2026-12-10)

## Scope and pins

One exposed development recording, `Test1_Full_rev.mp4`, SHA-256
`877c6d39d34ccfb302865ed44f7e08949b0f72be2833f71777066f837e6b8bd6`,
17,268 source/canonical frames, 30 fps, native 1920×1080, analysis 1280×720.
The original independent single-review pilot and [measured matrix](../data-annotations/production-comparison.md)
are frozen; all annotation and source/proxy hash checks passed. The original
production run used `b0446e9bb0607d1c2deb241d4ff7fe2c8b9dc1b9`, CPU-dev.
The tuning branch starts at `7346c5af8cacfb3c17517a4dc344221958fc83ab`
with identical production bytes and Tune Vision Pipeline v0.1.2 (16 installed
package files; installed bytes match repository export digest
`2caafe0abda89bc7bda88793c57fab6b63cc5aaad02d6b7c38be5e27f01df5b3`).
The branch's new source/config changes are fingerprinted
in each run receipt. This is not an independent held-out cohort.
No additional gold labels were generated or used by inference/replay.

Both GPUs still fail real Torch CUDA arithmetic (error 804). The loaded
kernel module is 580.178.04, installed module 580.196.07; NVML 580.196
reports driver/library mismatch. Torch 2.14.1+cu126, CUDA 12.6 package;
experiments use existing CPU runtime, no driver changes or reboot, no
installation into the production environment. The previous complete CPU
inference took 2,344.64 s; fresh paired prefixes run only through frame
1499 with complete temporal context from frame zero. No claim of real-time
deployment performance or independent GPU validation.

## Architecture and observed funnel

The ordinary `SessionRunner` → configured sport plugin →
`BadmintonSession.perceive/ingest` → domain component registry is retained.
Shuttle raw detection uses TrackNetV3 torch-cpu fp32, checkpoint
`df867641a02712b021f04548ff4b1208ddfdb47f629ab2094ceb978667e83b1a`,
512×288, eight RGB frames with median background, threshold .5, step 8,
bounded flight mask. The provider's heatmap support is not calibrated
probability. RF-DETR Nano ONNX CPU boxes, RTMPose-M ONNX CPU pose, OpenCV
racket geometry, RapidOCR package ONNX CPU, deterministic activity/rally,
contact fusion, stroke rules and score reconciler are the actual baseline.
The `inference.json` receipt records actual model and provider pins, not
merely requested model names. Each stage retains its owning state and
source/proxy frame evidence. See [court](court-calibration.md),
[shuttle](shuttle-observation.md) and [association](shuttle-association.md).

| Stage | Observed baseline and first supported loss |
|---|---|
| Court / scene | 16,941 valid main frames / 17,268; 4.84 native-pixel mean error on four reviewed corners at frame 1200. No reason to recalibrate this source for the observed contact errors. Retain cuts and invalid geometry. |
| Shuttle raw localization | 42/44 reviewed visible samples within 10 native px; 11,723/17,268 raw observations; not a dense true-negative denominator. High-flight exits and competing body/white-object peaks are not one physical shuttle by default. |
| Association/acquisition | No typed `sa` or acquisition request in baseline. No current association on any frame. Detector 4,294, pose 4,277 frames; exact-candidate freshness differs from track availability. |
| Contact candidate | 364 live events; 10/13 reviewed hits matched within ±3 frames; 6 false positives in that single reviewed rally. Numerical NMS and downstream rally cancellation are distinct losses. |
| Physical impact | All 364 insufficient (unknown observation provenance); motion sensitivity null in baseline. True physical evidence must not be manufactured to let later stages pass. |
| Player / pose / racket / tracking | One reviewed frame: IoU .967/.897, 17/23 joint locations within 10 px, far racket head absent. 140/364 candidates have a fresh player; 91/364 have fresh player plus independent swing/racket cue. No dense named episode, mask or speed truth. |
| Shot family | All 364 unknown; supported next flight endpoint missing for all; 224 also missing current provisional hitter geometry. Existing classifier appropriately abstains. |
| Rally / terminal / point | 47 rally ends, no resolved owner or points. Reviewed rally 831–1251 split into two segments; best IoU .442. Floor observation fails terminal-rest jitter gate, not an invitation to infer a winning score. |
| OCR / identity / score | 241/241 emitted reads at stable appearance-propagated frames, yet 34/56 cluster coverage, raw first read 1440; 215 display events with no named-slot mapping. One 1:1 score appears only 1328–1337 across camera transition. |
| Movement / analytics | 4,702/17,799 unique matched proxy ground-position proposals, 0.68 m mean agreement; physical 3D speed, dense segmentation, HOTA/IDF1 and full-match score not independently measured. |

Within the reviewed rally the baseline funnel is 13 eligible contacts →
10 time-matched emissions → 4 observed participant geometry side hypotheses →
4 correct geometric sides, **not named identities**. All other contact
opportunities remain unassigned at the corresponding stage.

## Frame-local diagnosis (source time = frame / 30)

Exact source/canonical PTS and original JPEG hashes accompany the output.
An exhaustive packet-to-source audit covers all 17,268 frames, but human
contact negatives are exhaustive only in the single reviewed rally.
The direct matching tolerance remains inclusive ±3 frames (100 ms).
Other published anchor timings are approximate, not a false-positive
denominator. Each conclusion below distinguishes observation, candidate,
selection and final publication.

| Source frames / seconds | Baseline outcome | Supported cause and counterexample |
|---|---|---|
| 831–833 / 27.70–27.77 | FN serve | Frame 831 selected p=.937 (8.14→101.28 analysis px/frame). Original provisional event retracted when 818–850 rally cancelled as only 33 frames < 60; not a detection miss. Raw misleading peaks 842–843, 848–850 appear near player/white shoes, before reentry. |
| 895–897 / 29.83–29.90 | FN drop | Last raw points 894/895; 896–900 unavailable. Frame 894 baseline p=.269, no current player, below .35. No two outgoing observed samples at 895–899. |
| 939 / 31.30 | FP | Airborne apex; speeds .95→2.40 px/frame, p=.578, proximity .096. Source 937–956 sheet shows player still preparing swing. |
| 945–946 / 31.50–31.53 | FN smash | True redirect/launch 3.62→40.38 px/frame, p=.507, proximity .702, losing six-frame NMS competition to 939. |
| 977 / 32.57 | FP | Slow flight apex (.61→1.52 px/frame); later actual net hit 986–988 must be preserved. |
| 997 / 33.23 | FP | Low-motion turn 1.15→2.87 px/frame, beyond one-cell guard; still unresolved. |
| 1024–1064 / 34.13–35.47 | Gap | 41 frames with raw shuttle missing, valid geometry, same shot 2. Last near top (461.8,54.3), upward velocity; reentry at 1065 (519.6,39.8) travelling down. Existing exit/reentry tracklet and curve checks support a bounded hypothesis, not interpolated impacts. |
| 1114 / 37.13 | FP | Slow apex 1.22→2.15 px/frame; source visually separates racket and shuttle. |
| 1202–1203 / 40.07–40.10 | TP control | Strong redirect at 1203, fresh participant plus swing. Preserve this legitimate lower-speed contact; physical evidence still insufficient without typed association and declared sensitivity. |
| 1215 / 40.50 | FP | Airborne apex .83→.98 px/frame, racket down; no jitter-scale racket proof. |
| 1250–1251 / 41.67–41.70 | Floor / FP at 1251 | Reviewed terminal floor, 4.18→.95 px/frame; cannot treat as a racket hit. Rest jitter near (510,437–445) violates current 15/fps=.5 px/frame criterion. |
| 1328–1337 / 44.27–44.57 | Missed visible 1:1 | Ten-frame stable board after transition. OCR every 60 frames plus main-camera policy excludes most of it. 1342 onward source jumps to 1:3; no two legal missing points may be fabricated. |

Source visual controls: `review/rally-1-2-contacts/shot-01-long_service.jpg`,
`shot-02-drop.jpg`, `shot-04-smash.jpg`, `shot-06-net_shot.jpg`,
`review/contact-1206-1217.jpg`, `review/rally-1-2-landing.jpg` in the
frozen annotation root. Local diagnostic frame images are keyed by exact
source frame in the new full audit. Visual checks are not new labels.

## Controlled operations and candidate selection

### A. Actual association provider, one-variable fresh prefix

The exact same source, canonical MP4, model pins, warm-start 24 seeds,
CPU-dev profile and fresh validation harness were paired from frame 0
through 1499. The prefix excludes terminal flush-edge scoring; no imported
calibration, score or identity review. The incumbent reproduced the 16
reviewed live contact frames and all direct shuttle errors. The challenger
adds the existing `coobserved-static-hypotheses-v1` v4 implementation
only. This requests fresh heatmap diagnostics and activates its existing
motion-driven acquisition policy, so detector/pose cadence may change.
Raw image-space locations are unchanged on every prefix frame.

| Prefix diagnostic | Incumbent | Association challenger |
|---|---:|---:|
| Contact TP / FP / FN | 10 / 6 / 3 | 11 / 6 / 2 |
| F1 ±3 frames | 69.0% | 73.3% |
| Valid court frames | 1,464 | 1,464 |
| Raw shuttle observations | 908 | 908 |
| Visible shuttle within 10 native px | 42/44 | 42/44 raw, 42/44 selected |
| Typed association records | 0 | 1,500 (900 eligible tracked/reacquisition selections) |
| Current detector frames | 320 | 384 |
| Pose frames | 318 | 382 |
| Racket frames | 309 | 371 |
| External anchor matches (prefix diagnostic) | 19/31 | 23/31 |
| Physically supported contacts / accepted points | 0 / 0 | 0 / 0 |

The recovered timing candidate is 894, one frame before reviewed 895–897.
Raw observations 896–900 remain missing: additional current player evidence
at 894, not a repaired detector miss, explains the reachable earlier contact
opportunity. No decline in measured player/pose at frame 1200 or court/raw
coverage. All six original false positives and both original rally
fragments remain. Typed association does not turn the prior static-hypothesis
provider's tracked status into proven physical continuity. No promotion.

### B. Exact full cached replay, existing motion reliability — rejected

Strict completed-layout adapter verifies original publication receipts, clean
recorded code pin, exported session against an isolated copy of the SQLite
catalogue, source/proxy SHA, profile, actual model/runtime identity,
strict chronological decoding and all 288 v26 packet digests. The original
runner did not publish an inference-time cache catalogue; hashes are captured
read-only after completion. With no intervention, semantic replay reproduces
all normalized live event payloads, counts and chronology exactly for all
17,268 frames. Original chart metrics also reproduced. No neural inference,
labels or reviewed roster are consumed by replay.

The pre-existing `contact-motion-reliability-v1` arm uses the prior declared
2.5/sqrt(12) = 0.7216878364870323 px sensitivity. It downweights uncertain
direction and relative impulse. Rejected: it removes all six FPs but loses
seven originally matched hits, recovering the smash only, yielding 4 TP /
0 FP / 9 FN (F1 47.1%). Approximate anchor recall collapses to 39/362.
Do not promote this provider wholesale.

### C. New opt-in contact-resolved-motion-v1

The narrow Tier B candidate leaves legacy scoring and NMS radius untouched.
Before NMS, a score-eligible observed candidate whose two fitted speeds are
both at or below **one actual observed heatmap cell per canonical sample**
(1280/512 = 720/288 = 2.5 analysis px/frame) is withheld unless a current
observed racket overlap is ≥ .5. The cell size is an explicitly declared
sensitivity, not a calibrated localization error, universal physical speed
law or a claim that a withheld candidate was not a hit. No interpolation,
unknown association, carried evidence, or weak numerical candidate is
promoted to confirmed physical contact.

The provider is registered in the domain plugin as stateless v1 with
typed WindowObs input and contact output v3, explicit model-free CPU
implementation and format-neutral candidate generation for singles/doubles/
unknown. It uses actual chronological frame/lookback/lookahead and scene
barriers of the incumbent; no new persistent state, engine changes, new
models, trained weights or external dependencies. Its explicit component
contract, effective configuration and fingerprint participate in the
existing pipeline/cache identity. Two provider source files changed; the
strict replay source-intervention manifest binds exact hashes and originally
recorded inputs. The old production/default profile remains untouched.

The eligibility trace records considered canonical references, score and
speed/racket decision, no observation/below-score/replay and admitted
frames before NMS; batches of at most 32 keep each trace record bounded.
Trace and untraced synthetic outputs match. Full real cached guard trace
has 863 complete spans and one output decision on each of 17,268 frames,
no missing/omitted decisions; 292 score-eligible low-motion frames
withheld (pre-NMS, not 292 events). All 442 focused raw numerical scores
match incumbent exactly. The full replay sees the same 288 raw packets.

| Full cached replay | Incumbent | Motion reliability (rejected) | New resolved-motion guard |
|---|---:|---:|---:|
| TP / FP / FN | 10 / 6 / 3 | 4 / 0 / 9 | **11 / 2 / 2** |
| Precision | 62.5% | 100.0% | 84.6% |
| Recall | 76.9% | 30.8% | 84.6% |
| F1 | 69.0% | 47.1% | **84.6%** |
| Approximate external anchors ±10f | 234/362 | 39/362 | 232/362 |
| All live contact candidates | 364 | 43 | 330 |
| Best reviewed rally IoU | .442 | .432 | .433 |
| Probable/confirmed impacts; accepted points | 0; 0 | 0; 0 | 0; 0 |

Every originally matched hit retained; frame 945 recovered; FP 939,
977, 1114, 1215 removed. FP 997 and 1251 remain; serve and drop remain
missed in this isolated guard arm. Geometry-side diagnostic 4/13→5/13
joint recall, not named identity. All 215 broadcast scores and source
calibration/format events match. No named winner, point or shot invented.
The late rally endpoint 1251→1260 and two lost approximate external
anchors are protected-regression warnings, not ignored improvements.
**Candidate status: development-only, no default promotion.**
It may help timing, but cannot by itself fix physical impacts or score.

### D. Fresh guard-only prefix through the normal application plugin

Fresh inference on the same 1,500 canonical frames, same full-source warm
seeds, source/proxy and model pins, and just the two new provider source
files plus explicit contact configuration. The full cached result's local
reviewed-contact gain reproduced **exactly**: 11 TP / 2 FP / 2 FN, F1 84.6%.
All 1,464 valid court decisions and all 1,500 raw shuttle coordinates or
absences match the fresh incumbent. Raw reviewed localization stays 42/44
within 10 px; direct frame-1200 player/pose results unchanged. The
semantic activity feedback changes detector/pose/racket scheduling on 11
frames (detector 320→331; pose 318→329; racket 309→320), not a new model
or hidden profile change. Prefix approximate anchors stay 19/31; 27
live contacts vs 29, physical impacts and points still zero. The same
second-rally endpoint extension to 1260 reproduces. A fresh full-match
candidate run and match-disjoint independent validation remain necessary.

The prefix evaluator rejects incomplete or mismatched receipt/source/model/
packet populations, checks the frozen labels before and after, enforces
the exact one-component change and writes a frame-level diff. The
paired fresh arm elapsed 269.34 s, the original fresh incumbent
397.83 s and association arm 436.32 s. They ran under different CPU
concurrency; these times are run-cost observations, not comparable lean
performance measurements.

### E. Physical-contact evidence follow-up, typed-association prefix

On the retained 1,500-frame fresh association arm, the strict diagnostic
semantic replay first reproduced the live fresh events exactly (zero
normalized differences). The one-variable challenger changes only to the
existing `contact-evidence-v1` provider with declared spatial sensitivity
0.7216878364870323 px. This is the one-cell uniform sensitivity used in the
historical experiment, not a calibrated TrackNet error covariance.
Unlike the rejected numerical motion provider in B, this provider
preserves baseline candidate timing and assesses motion evidence separately.

All 35 live contact frames and four rally boundaries stayed identical.
The 11/6/2 direct candidate timing counts stayed identical. Probable
physical impact improves 0→2 of 13 reviewed contacts (1071 and 1203), no
false probable events in the reviewed rally; probable trajectory 0→5
of 13 (961, 1071, 1095, 1175, 1203). No physical events are automatically
marked confirmed. Remaining missed impact gates are association unresolved
(917, 987, 1015, 1129, 1231), no fresh player (961,1175), no swing/overlap
(1095) and insufficient motion evidence (894). No named identity or accepted
point. All 17 live reviewed-window shot families are still unknown;
one estimated clear at frame 465 outside direct reviewed coverage is
not a measured correctness gain. This is a cached development opportunity,
not a fresh combined run or an interaction test with the new guard.

### F. Rally evidence successor, isolated cached prefix

The evidence-only baseline from E again reproduced with zero normalized
live-event differences. The one-variable successor selects the existing
`rally-evidence-tracklets-v1` provider with the exact historical experimental
parameters: reconstruction and motion guard false, exit recovery true,
curve exit false, short-exchange evidence true, terminal contact evidence
false. It changes no perception, contact provider or score policy.

The 41-frame gap at 1024–1064 is bridged by coherent observed exit/return
proof at all 41 frames. The first gap frame has actual available-through
1079 (bounded lookahead, not a future frame claimed observable now).
The two original rally fragments [891,1023] and [1066,1251] become one
[891,1251]; best overlap against the single reviewed [831,1251] rises
**44.2% → 85.7%**. Terminal frame remains correct. All 35 contact frames,
direct timing 11/6/2, two probable impacts, five probable trajectories,
unresolved names, unknown reviewed shot labels and zero points are
unchanged. First serve still missing: the earlier raw competing peaks
violate accepted exit/return brackets; short-exchange admission lacks an
independent pair (only candidate 831). This is useful development evidence,
not a full match or new release. A fresh run must verify interaction with
acquisition and the separate resolved-motion guard.

### G. Bounded OCR resolution intervention — rejected

Separate diagnostic (14 exact canonical frames, same frozen proxy).
At 1280×720, the original top-left corner crop is 576×180. Compare the
native crop to one predeclared 2× bilinear resize (1152×360); map all
OCR polygons back before the unchanged nearest-name-current-column-v2
parser. Same RapidOCR 3.10.0, actual ONNX CPU execution, two threads,
det/cls/rec model hashes recorded with the evidence; no fallback or
weights changes. Eleven visible reference frames are eligible.
Native parser reads 6/11 exactly; resized 3/11. No recovery of five missing
lower-digit observations and three previously correct native reads lost.
Both abstain at no-board frames 420/780; both correctly read 1:1 at 1328,
1:3 at 1440/1500. Transition frame 1340 excluded from score accuracy.
Median direct OCR-only times 2.086 s native and 2.040 s resized, so a
retry would add around two seconds with no observed benefit.
Reject simple resolution-only retry. Next independent hypothesis is a
generic layout-bound row/digit crop, plus separate cadence/camera
acquisition experiment; do not change rules to infer missed scores.

## Remaining work, in dependency order

1. Carry typed association/acquisition through the genuine pipeline;
   test competing peaks around 842–850 and visible high-flight negatives.
   Do not assume raw track availability means continuity. A fresh
   interaction comparison of association plus guard is distinct from the
   one-variable arms; do not add their gains arithmetically.
2. Freshly replay the evidence-only successor profile and separately
   compare its interaction with the guard. Improve freshness of
   participant geometry/racket cues with source-bound
   singles and four-person controls. Physical impact, timing, side,
   named identity and accepted point are separate metrics.
3. Run the evidence-aware rally successor on full chronological fresh
   inputs and protected independent breaks. A second exit/reentry is
   supported on this prefix; the first serve gap has competing false
   peaks, not just missing visibility. Global timeout inflation would join genuine breaks.
   Preserve floor vs racket terminal and camera barriers. Diagnose terminal
   rest under observed localization noise with independent terminal labels.
4. Stroke families: first prove supported consecutive flight endpoints
   and actor geometry; quantify unknown coverage, per-class confusion,
   and joint timing+class, not selective accuracy on nonexistent classes.
   Do not assign shot types solely from a formula or source label lookup.
5. OCR: direct CPU recognition sees both names at early visible 0:1
   frames but misses lower digit; existing parse correctly abstains.
   The simple 2× crop resize is rejected. Compare a layout-bound
   row/digit crop and adaptive acquisition around
   image-evidenced board changes with `all_image_broadcast_overlay` as
   separate experiments, retaining alternate/replay provenance and
   independent corroboration. The ten-frame 1:1 state cannot be reliably
   sampled twice at 60-frame cadence. No configured name/roster exists;
   slot mapping needs actual evidence and legal increments, not external
   labels injected into inference.
6. Assess full-match player identity, segmentation, pose, speeds and
   tactical analytics only with corresponding reviewed data: the single
   frame and independent proposal agreement are insufficient. Add new
   match-disjoint labelled singles, doubles, cuts/replays and multi-court
   negative control groups. No independent-groups confidence interval
   calculable on this one exposed match; verdict is inconclusive for
   deployment, even if local development metric improves.

## Reproduction and evidence

Use the existing approved environment, no dependency sync or production
writes. The independent reference and original completed comparison are
unchanged in `Data-annotations/artifacts/benchmarking/`:
`test1-ground-truth-20261210/` and
`test1-production-comparison-20261210T061455Z/`.

New ignored local evidence:

- `$HOME/.local/share/sport-analytics/benchmarks/test1-tuning-20261210T152643Z/`:
  frozen input hashes, experiment request, actual fresh prefixes
  `fresh-incumbent/`, `fresh-association/`, `fresh-resolved-motion/` plus
  receipts, logs and `paired-association-evaluation/comparison.json`,
  `paired-resolved-motion-evaluation/comparison.json` and pair receipt
  with frame-level coverage.
  `baseline-frame-audit/frame-audit.csv`, JSONL, receipt and exact source
  overlays for nine errors and the 1203 control.
  `contact-evidence-prefix/` and `rally-evidence-prefix/` bind baseline
  parity, individual interventions, actual exit/return trace, complete
  event ledgers and metrics. `ocr-resolution-prefix/` records the
  paired OCR test. Script
  `evaluation/annotations/audit_frozen_comparison.py`.
- `artifacts/benchmarking/test1-tuning-semantic-replay-20261210T152843Z/`:
  `incumbent/`, `contact-motion/`, `contact-resolved-motion/`
  with complete event proofs and source snapshots. Read
  `resolved-motion-metrics.json`, `resolved-motion-trace-summary.json`,
  `contact-resolved-motion/contact_guard_trace.jsonl`,
  `paired-metrics.json`, and each `replay_manifest.json`.
- The fresh prefix evaluator is
  `evaluation/annotations/compare_tuning_prefix.py`; strict own-cache
  replay is `evaluation/tools/production_external_semantic_replay.py`.
  Neither tool writes to a prior run or uses reference labels as inference
  inputs. The frozen scorer and source identities determine scope.

Independently selectable **experimental** profiles:
`experimental-test1-shuttle-association-v1` and
`experimental-test1-resolved-motion-v1`. Also
`experimental-test1-association-contact-evidence-v1` is the next
physical-evidence experiment relative to the association profile;
`experimental-test1-association-contact-rally-v1` adds only the tested
rally provider relative to that profile. All are CPU-dev based;
the resolved-motion profile's 2.5 analysis-pixel cell is explicitly appropriate for the
Test 1 1280×720 analysis frame and 512×288 TrackNet grid. For other analysis
sizes or models, declare the actual sensitivity; do not carry a pixel constant
blindly. Use fresh output directories and the approved model source with
`evaluation/annotations/run_production.py`. Record the new run's source,
actual profile/device, label freeze and full CPU result; never compare
a partial run as a full match. Rollback is selecting unchanged `cpu-dev`.
Existing production sessions, jobs, source evidence and models were preserved.

## Verification and disposition

- 2,966 existing and new engine/badminton CPU regression tests passed,
  one existing optional source fixture skipped. This includes the 130
  focused contact, physical evidence, motion reliability, observation,
  racket, scene and new provider controls.
- 96 focused semantic replay/layout/strict intervention tests passed.
  Ruff and Git whitespace checks passed on the changed source.
- The template non-badminton engine/plugin tests and baseline fixture
  behavior are unchanged; production defaults and engine code not changed.
- Full cached and fresh reviewed direction agree. An independent
  match-level confirmation is unavailable; candidate disposition
  is **inconclusive for promotion**, not a release assertion.
- See [paired iteration matrix](test1-iteration-1-matrix.csv).
  This table deliberately separates full cached replays and fresh
  chronological prefixes. No arithmetic combination of separate gains.

### Prepared full-length next trials

The local tuning root contains four new, empty isolated prepared trial
directories `prepared-full-<profile>/`, one for each experimental profile.
`prepare_tuning_run.py` verifies the original immutable source/reference,
copies the exact freeze receipt, retains the metric definitions, and pins
the new actual core source bytes, runner, profile and branch. The
separate production runner verifies those execution pins without
consuming annotation data; the scorer checks the same request, preserved
protocol and reference hash again. If code changes, preparation must be
repeated in a new run directory. No inference has been started in these
prepared full-length directories.

For a later full-length development trial use the original source and
isolated verified model source recorded in the prepared request and
original comparison. Run the existing `run_production.py` with the
selected experimental profile and output directory, followed by
`compare_production.py --run <prepared-directory> --reference <frozen-reference>
--output <prepared-directory>/final-evaluation`. The original comparison
remains the full incumbent. Use the same source-bound contact and
coverage metrics; do not retune or relabel the reference.
The physical-evidence prefix helper was executed from stdin; a clearly
marked syntax-checked reconstruction and provenance receipt are saved
with that experiment, not represented as an authenticated executed file.
