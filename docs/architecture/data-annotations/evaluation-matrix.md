# Measurement contract: golden badminton analytics datasets

The reference unit is an immutable (source SHA-256, stream, PTS, timebase,
native dimensions). A canonical frame index is an additional, proven mapping.
Every label includes observable/hidden/ambiguous/not reviewed/absent (reviewed
negative), provenance, review status, uncertainty and applicable eligibility
mask. An unknown is **not** a false negative; do report the unknown and
abstention denominators. Time intervals are inclusive frame endpoints; time
error to an interval is zero inside, otherwise nearest endpoint. Match events
one-to-one before scoring. Report eligible-only, coverage and unconditional
end-to-end results separately. Do not count unreviewed labels as correct.

## Current Test 1 result — iteration 2

The metric rules and frozen reference below did not change. The same complete
video was evaluated after a fresh backend run on the opt-in candidate:
contact F1 **69.0% → 88.9%** and best reviewed rally IoU **44.2% → 84.0%**;
one correct shot family out of 12 matched contacts; observed score coverage
**34/56 → 38/56** appearance clusters, no accepted points. Full-video
approximate anchors rise **234/362 → 267/362** but cannot supply an exhaustive
negative population. The three frames with ambiguous shuttle visibility
remain excluded. Perception scene quality metrics remain unchanged, not
proven elsewhere. The two latest runs are explicitly compared in the
[measured spec](measured-matrix.md), [paired CSV](measured-matrix-iteration2.csv)
and [updated Word report](02_Test1_Evaluation_Matrix_Results.docx).
The [frame trace](../vision-pipeline/test1-tuning-iteration-2.md) identifies the
remaining failures and local evidence. No new claim of full-match gold,
accurate scoring, GPU/live latency, or production promotion is made.

## Metrics by component

| Component | Independent label / unit | Metrics, denominators and failure categories |
|---|---|---|
| Input/acquisition and clock | Source hash, stream, frame/PTS, cut/replay/repeated frame, visibility, speed | SHA/PTS matching; missing/duplicate/reordered frame counts; canonical/source mapping error (frames/ms); sync drift; cut/replay P/R/F1, boundary MAE; native aspect/rotation. A frame duplication in original isn't a dropped prediction. |
| Target court / geometry | Per-camera court ID, physical marked line intersections, court polygon, net floor and top, visibility | Court ID selection precision/recall (including wrong/adjacent court negatives), polygon IoU, vertex reprojection MAE/RMSE/p95 px and normalized diagonal; line distance, line-family completeness, net top/floor separately; valid-court coverage, wrong-court false acceptance, calibration/reacquisition latency; homography ground-control metre MAE. Wrong court must abstain. |
| Format and roster | Singles/doubles/team/unknown episode, visible participants and source-confirmed identities | Episode accuracy/macro-F1, confusion incl unknown, change detection delay, roster completeness, false-single-on-occlusion/multi-court, team vs named identity; domain capability gate. |
| Player detection | Visible person boxes, truncated/occluded masks, distractors | AP@[.50:.95], AP50/75, P/R/F1 and miss/false-positive rates; tiny/far/occluded/near/doubles strata; per-frame player-count MAE and exact-count accuracy. |
| Multi-object tracking and identity | Per-frame box, persistent physical player/track episode, side/team mapping, occlusion | HOTA/DetA/AssA, IDF1, ID switches, fragmentation, mostly tracked/lost, MOTA/IDP/IDR; visible-frame continuity, split/merge errors, reacquisition time, named/team coverage; distinguish side-change from identity-switch. |
| Player segmentation | Visible instance mask, uncertain boundary/occlusion | Mask AP, mean IoU, Dice/F1, boundary F-score, per-instance false merges and holes; evaluation excludes ignore pixels, includes reviewed absent instances; mask coverage and temporal consistency. |
| Pose / body movement | Named anatomical joint positions, visible/occluded/unobservable, body instance; manual action intervals | OKS AP (fixed published sigmas/schema), PCK/PCKh or normalized body-box PCK, pixel MAE/p95, joint-type and visibility strata; left/right swaps, bone-length consistency diagnostic; observable footwork action F1/temporal IoU, uncertainty. No 3D pose truth from monocular model. |
| Player locomotion | Reviewed ground-supported shoe/foot point, contact state, court metres, time | Image px and metre MAE/RMSE/p95; zone macro-F1, step boundary F1, support-state accuracy; integrated path-length error %, speed/acceleration MAE only on consecutive verified ground-supported intervals and consistent clock; peak speed error, direction angular error, coverage per valid second, no gap bridging. Heatmaps Wasserstein / distribution divergence, per-zone dwell duration error. |
| Shuttle detection and visibility | Visible center/extent or motion-streak support, visible/occluded/out-of-frame/absent/ambiguous; uncertainty | P/R/F1 at 3/5/10/20 native px (report normalized coordinates too), localization MAE/RMSE/median/p95; missed and false candidates/frame on exhaustive reviewed windows, visibility confusion; top-k candidate recall vs selected track recall, valid-frame coverage; blur, net, background, near/far, extreme speed. |
| Shuttle tracking | Frame-series validated visible centers, true continuity breaks | Track recall, fragmentation, dropout duration, trajectory RMSE/p95, temporal jitter, reacquisition frames, interpolation error separately; no inferred positions promoted to observed. |
| Racket detection and tracking | Racket grip/head center, projected plane/extents, identifiable holder, blur | Keypoint PCK/pixel MAE, racket AP/IoU if polygon present, holder attribution accuracy, tracking fragmentation, visibility/abstention, swing interval IoU and approximate 2D angle error; no 3D orientations or true speed absent calibrated evidence. |
| Physical speed and trajectory | Synchronized calibrated 3D ground truth / high-speed reference; or only 2D image track | Separate 2D px/s and 3D m/s; position/speed MAE/RMSE/p95, relative error, peak speed, launch/landing angles, net-crossing height/time, flight duration, verified uncertainty calibration. Test 1 true 3D speed is **not evaluable**. |
| Racket–shuttle contact | Inclusive contact interval, evidence marks, hitter/team; exhaustive negatives in reviewed rally | One-to-one P/R/F1 at ±0/1/2/3/6 frames (30 fps: 0/33/67/100/200 ms) to interval; signed lag/MAE/p95, duplicates, misses, false contacts/min, hitter/team accuracy conditional on matched hits **and** joint end-to-end event+identity F1; occluded contact ambiguity coverage; impact vs net/floor/fake swing. |
| Shot recognition | Hierarchical raw and mapped shot type, subtype, hand side/around-head, unknown, linked contact | Macro/micro F1, balanced accuracy, per-class P/R/support and confusion, top-k accuracy, hierarchical penalty, calibration ECE/Brier/negative log-likelihood on eligible probability outputs; risk–coverage at abstention thresholds. Conditional on true matched contacts then joint end-to-end hit+hitter+shot F1 with misses/false events. Do not collapse classes by convenience or invent confidence scores. |
| Rally state/segmentation | Active start (service impact), end (terminal fault/floor contact), pauses/replay/unknown, final hit separate | Segment temporal IoU, P/R/F1 at IoU .3/.5/.7, framewise active-state macro-F1, start/end signed MAE/p95, over/under segmentation, duration error, shot count and sequence edit distance, false rallies between points; interval-censored boundaries. |
| Point decision / landing | Reviewed terminal reason, shuttle floor contact, in/out (line belongs to court), winning team/player, uncertainty | Landing metre/pixel error, in/out/fault P/R/F1 and confusion, winner conditional and end-to-end, rule violations/unknown, false-awarded-point rate; near-line uncertainty; no force-fitting final score. |
| Displayed scoreboard and scoring | Source-visible numeric rows, name/team mapping, game, serve indicator, prior-game score, visible transition intervals; independently accepted point | Row exact numeric accuracy, whole-state exact match, OCR character error, visibility/abstention, per-point transition P/R/F1 and delay, signed score drift/MAE, invalid/decreasing changes, missed/extra points, score sequence edit distance, final game/match exactness; source cut gaps unknown. Score display latency vs true rally end separate from processing latency. |
| Tactics and analytics | Annotated hit/landing zones, foundation verified state, objective context; expert rubric where subjective | Zone P/R/F1, placement distribution divergence, rally/shot totals absolute/relative error, shot profile/sequence agreement, court coverage/position displacement, service/return patterns and workload; tactical quality ratings weighted kappa/ICC/MAE, agreement and confidence; score-pressure strata. Captions: factual precision/recall, temporal consistency, hallucination rate; language similarity secondary. |
| Observable reactions and behavior | Explicitly visible gestures, posture/footwork/action intervals; expert reports only for subjective rating | Action class macro-F1/event IoU; overall match context from score and observed events. No automatic internal mood or psychological labels; record unobservable. |
| Runtime/resource and resilience | Independent clock, hardware/software, stage manifests, deterministic inputs | Real-time throughput fps vs media fps, per-stage p50/p95/p99 latency, capture-to-overlay/point publication time, queue depth, dropped frames, GPU/CPU utilization/memory, peak disk, cold/warm cache correctness, crash/recovery/resume determinism, cost, reproducibility. Report device and timebase; offline edited clip cannot prove real-world latency. |

## Eligibility, annotation QA and benchmark protocol

* Gold requires independent review/adjudication, provenance, complete reviewed
  positive and negative scope, explicit visibility/uncertainty. Store separately
  single-review, external human/raw, external alignment, machine proposal,
  verified absence, ambiguous and unknown. Report coverage for each component
  and strata; don't combine scores across statuses.
* Include true singles, doubles, multiple courts, camera changes, temporary
  crop/replay/cuts, lighting, occlusion, partial court, far small shuttle,
  racket blur, adjacent players, incorrect target, point and score conflicts.
  Test 1 is one edited singles match only; it cannot qualify doubles or
  multi-court or capture live latency. Maintain dataset-level capability flags.
* Independent reviewers double-code hit timing and shot types; report interval
  overlap, per-class Cohen's kappa or Krippendorff alpha, joint error, mask IoU,
  event agreement, reviewer disagreements and audit samples. Adjudicate without
  looking at candidate pipeline outputs. Publish reviewer roles/decision
  versions, hashes and immutable release.
* Predeclare thresholds and tolerance grid. Don't optimize using held-out test
  footage. Split by original match and source/camera; no overlapping edit
  clips across splits. Include confidence intervals (bootstrap by match/rally,
  not independence of adjacent frames). Compare identical videos and eligible
  masks to frozen incumbent, pairwise delta + failure slices; evaluate all
  components separately then end-to-end. Unknown and abstained are explicit.
* For initial Test 1 QA, exact timing comparison and approximate pose/masks
  are diagnostic only. Only source-bound single-review samples exist, no
  independent second reviewer. Metric values do not establish production
  accuracy. Freeze review labels before evaluating any pipeline candidate.

Executable reference evaluator: `evaluation/annotations/evaluate.py` includes
interval error, exact one-to-one chronological event matching, box IoU, mask
RLE decoding/IoU and visible-joint PCK. It runs on actual Test 1 pilot labels,
not the production pipeline. More complex MOT/OKS/mAP need the corresponding
independently adjudicated dense labels and standard implementations.
