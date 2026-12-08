# Historical evaluation and research evidence

This is a **historical supplement**, not a second maintained pipeline specification or a new
benchmark. The [comprehensive technical audit](BADMINTON_ANALYTICS_COMPREHENSIVE_TECHNICAL_AUDIT_AND_MODEL_EVALUATION.md)
contains the current inventory, full component/model matrices, latest saved evaluation,
hardware/resource comparisons and adoption gates. The
[annotation-driven validation index](../evaluation/ground_truth_validation/reports/CURRENT_VALIDATION_INDEX.md),
[consolidated results v2](../evaluation/ground_truth_validation/reports/CONSOLIDATED_EVALUATION_ALL_RESULTS_20261113_v2.md)
and [first-principles diagnosis guide](../evaluation/ground_truth_validation/reports/EVALUATION_FROM_FIRST_PRINCIPLES_AND_DIAGNOSIS_SPEC.md)
are authoritative for saved per-video evaluations, component fields and calculations.
The additional evidence below retains earlier distinct experimental comparisons,
reference provenance, reusable annotation procedures and archival limitations.

**Historical source access:** all retired tracked Markdown reports, original tables,
individual rows, citation URLs and detailed protocols remain retrievable without
modifying the active tree from `b43e06a06e722a4b4b2b24225d159f07c4caaf15`, for example:

```sh
git show b43e06a06e722a4b4b2b24225d159f07c4caaf15:research/PRODUCTION_READINESS_EXPERIMENT_RESULTS.md
git ls-tree -r --name-only b43e06a06e722a4b4b2b24225d159f07c4caaf15 research/
```

Historical report filenames below denote those exact Git blobs, not new working-tree
files. Raw datasets/predictions and their SHA-bound manifests are different artifacts:
the existence of a historical Git report does not imply every ignored input, cache or
original video can be replayed today.

## 1. Distinct older benchmark cohorts (November 2026)

All Test1 arms use the unchanged 36 supplied generated-interval references, 30 FPS,
half-open spans and one-to-one maximum-cardinality/IoU matcher ≥0.5. These are
**exposed development** comparisons, not independent sporting or contact truth.
Original Test1 source SHA256
`877c6d39d34ccfb302865ed44f7e08949b0f72be2833f71777066f837e6b8bd6`; reference SHA256
`30651cf7238924d6a5072b1dd71d34ca5839cd5b842f696e745229033ae4f887`.

| Historical Test1 condition | TP / FP / FN | F1 | Matched mean IoU | Start / end MAE frames |
|---|---:|---:|---:|---:|
| Frozen original | 30 / 19 / 6 | 0.70588 | 0.763315 | 49.43 / 40.40 |
| Fresh v1 | 35 / 4 / 1 | 0.93333 | 0.817808 | 45.77 / 16.31 |
| Fresh mask + qualified tracklet | 36 / 0 / 0 | 1.00000 | 0.867622 | 29.1389 / 10.3333 |
| Fresh static-ambiguity association | 36 / 0 / 0 | 1.00000 | 0.867622 | 29.1389 / 10.3333 |
| Fresh association + scene barrier | 36 / 0 / 0 | 1.00000 | 0.871026 | 28.2500 / 10.4722 |

Historical source: original `301baf08`; fresh-v1 `3653b0de`; mask/tracklet
`33d3a5b1`; final fresh pair `85993259`. Selected mask/tracklet and final two
arms took 1516.497, 1649.780 and 1794.365 s, respectively (11.3868, 10.4669,
9.6235 source FPS). Sampled worker GPU memory 2880/2888/2894 MiB. The latter pair
shared CPU/IO while running on separate GTX1080Ti GPUs; no isolated speedup claim.
Detailed comparison sources: historical `final_benchmark_report.md`,
`next_session_final_report.md`, `regression_report.md`, `GPU_PERFORMANCE_REPORT.md`,
`PRODUCTION_BOUNDARY_REVIEW.md`, and `PRODUCTION_READINESS_EXPERIMENT_RESULTS.md`.

The old eight-video cohort (distinct from the latest validation index) had 416 generated
references, 442 predictions, 377/65/39 TP/FP/FN, micro F1 0.878788 and matched
mean IoU 0.854244. Per-video P/R/F1 and IoU are preserved in master §9; additional
pooled matched start/end RMSE was 48.408765/38.668077 frames and signed bias
+17.222812/−8.408488 frames. Duration MAE/RMSE/bias was 1.261450/2.150160/−0.854377 s.
Matched statistics exclude FN; no endpoint error is invented for misses.

| Historical cohort test | Worker s / source FPS | Parent wall s | Sampled worker GPU MiB | Sampled tree RSS bytes |
|---|---:|---:|---:|---:|
| 1 | unavailable | 2037.224 (failed publication) | 2126 | 3068030976 |
| 2 | unavailable | 3643.507 (failed publication) | 2122 | 3052724224 |
| 3 | 858.445 / 9.801 | 864.429 | 2130 | 2827141120 |
| 4 | 2004.809 / 9.993 | 2012.032 | 2126 | 2992701440 |
| 6 | 1984.002 / 9.030 | 1992.107 | 2128 | 2848849920 |
| 7 | 1034.104 / 10.371 | 1039.893 | 2122 | 2906685440 |
| 9 | 3718.272 / 8.917 | 3729.350 | 2122 | 3005173760 |
| 10 retry | 4421.866 / 8.398 | 4433.867 | 2124 | 3048800256 |

The two historical Test1/Test2 workers processed all frames but failed catalogue
publication. Independently verified completion is not a successful original worker
receipt. See historical `CONSOLIDATED_SEQUENTIAL_BENCHMARK_REPORT.md`,
`PIPELINE_REPAIR_IMPLEMENTATION_REPORT.md`, `PIPELINE_PERFORMANCE_REPORT.md`.
This cohort had 159 gap, 213 stationary, 69 cut and 1 flush closure; all 442
winners and all 4874 stroke actors unknown. Of 4874 physical-impact estimates,
1640 ambiguous, 2526 insufficient, 708 probable, none independently confirmed.
No label or frozen metric was changed by document consolidation.

The original Test1 cache had 11767 raw shuttle observations/17268 frames
(68.14%); reconstructed usability is not observation. Eleven GT intervals overlapped
multiple predicted intervals and 34 provisional starts were retracted. A legacy
repeated painted-T peak with near-zero incoming velocity misleadingly amplified
relative impulse; association mitigated suspect contact 12766 while preserving
all 36 intervals. GT31's old flight mask discarded 16 above-threshold peaks;
image-ceiling admission restored observed anchors without inventing coordinates.
Generic broad contact gates, unconstrained recovery and tuned timing offsets
were rejected. See original `next_contact_scene_report.md` and
`next_temporal_root_findings.md` for full causal rows and failed controls.
A camera/edit barrier splits observation episodes, not necessarily physical points.

## 2. Supplemental component/resource experiments

**TrackNet window overlap**, source `3859f832`, fixed 12×180-frame windows,
same decoded frames, masks, checkpoint, threshold 0.5, FP16, batch4 and fixed median
background. The sole intervention was step8→4; paired order alternated. This
window context differs from production's original 60-frame/rolling-background path.

| Strategy | Frames | Accepted output samples | Wall s | Component source FPS | Peak CUDA allocated / reserved bytes |
|---|---:|---:|---:|---:|---:|
| Step 8 | 2160 | 1582 (73.24%) | 20.355 | 106.11 | 1133421056 / 1874853888 |
| Step 4 | 2160 | 1567 (72.55%) | 29.722 | 72.67 | 1133421056 / 1874853888 |

No seven-out-of-eight frame skipping; output slots were complete in both.
No independently reviewed localization labels; coverage is not recall.
Step4 cost more and was not selected. Source: historical
`shuttle_model_comparison.md`, `research/audit_c_paired_inference.py`,
`artifacts/benchmarking/experiments/tracknet_window_pair/`.

**Analytics checkpoint ownership/CPU scaling**, original `181cb91`, owned persistent
linked journal replaces complete-history deepcopy. Same typed inputs and exact
restored public values; wall medians of five untraced checkpoints; separate tracked
allocation sample. Restore remains linear; append now owns input copies.

| Journal operations | Old → new checkpoint median ms | Old → new allocation bytes | Old → new append ms | Old → new restore ms |
|---:|---|---|---|---|
| 100 | 1.470598 → .000623 | 145608 → 48 | 1.653 → 6.261 | 1.647 → 2.477 |
| 1000 | 15.177686 → .000499 | 1729224 → 48 | 14.270 → 62.348 | 16.635 → 22.839 |
| 5000 | 85.189013 → .000461 | 8747688 → 48 | 70.110 → 306.494 | 116.046 → 113.648 |

Near-timer-resolution timings are not stable tail estimates or an end-to-end speedup.
The structural O(1) checkpoint contract is stronger evidence; retained tokens may
retain branches/history. Source: historical `ANALYTICS_CHECKPOINT_REPORT.md` and
`production_analytics_checkpoint_probe.py`.

The Nov5 GPU microprobe used one initial and five fixed-input forwards per model on
physical GTX1080Ti GPU1. RF-DETR had 758 CUDA optimized nodes and no CPU partition;
RTMPose had 185 CUDA and two CPU int64 shape nodes. Warm median RF-DETR/RTMPose
18.328/5.383 ms, TrackNet FP16/FP32 27.877/21.564 ms (internal actual dtype,
export FP32 in both), sampled GPU PID peaks 416/294/578/630 MiB. Fixed order
and profiling overhead confound precision comparisons; no FP32 promotion.
Later master §13 covers further measured model/resource comparisons. The
Nov6 OCR25-input medians CUDA / CPU-four / CPU-default were 8431.106 / 1388.176 /
658.362 ms (same decoded text/boxes/score rows all 25, raw equivalence at 1e-4
failed on 14). This was a shared-host component result, not a full-video speedup.
Prior model-only and media/resource receipts and their exact commands are
recoverable in `GPU_PERFORMANCE_REPORT.md` and `PIPELINE_PERFORMANCE_REPORT.md`.

## 3. Exposed external references and four-player evidence

Actual Nov5 source-frozen full-clip stress runs `85993259`, with all gaps included,
published anchors/classes and frozen **draft** source offsets. Every prediction,
including provisional/unknown contact, was evaluated; no truth input to inference.

| Clip | Frames | Published anchors / contacts | ±3 frames TP/FP/FN | F1 ±3 / ±6 frames | Correct classes on ±3 matches | Unknown predicted classes |
|---|---:|---:|---|---|---|---:|
| India singles | 4800 | 85 / 89 | 64 / 25 / 21 | 73.56% / 73.56% | 3/64 | 70/89 |
| Denmark singles | 3300 | 39 / 33 | 25 / 8 / 14 | 69.44% / 69.44% | 1/25 | 30/33 |
| Published doubles | 3600 | 45 / 35 | 21 / 14 / 24 | 52.50% / 67.50% | 1/21 | 27/35 |

Micro contact F1 67.48%/71.17%; recording macro 65.17%/70.17% for the two
tolerances. Not certified physical contact precision, named attribution or
new blind generalization. Motion-reliability alternative reduced recall;
geometry-bracket shadow changed no contacts/rallies/actors and recovered
some classes at substantial wrong-class cost (correct matches 3→11/64,
1→6/25, 1→3/21). It was not promoted. Prior coarse Test7 run:
31 primary legacy references, 29/3/2 TP/FP/FN, F1 .920635, IoU .774815,
start/end MAE 33.8621/19.7586 frames; coarse whole-second convention matters.

In that 3600-frame doubles run, raw coverage was 0 people on 1737 frames,
2 on 2, 3 on 142, 4 on 1719. Four distinct local track keys on 1719 frames,
four freshly matched detector boxes on 597, 4419 exact-current pose rows,
904 raw selected shuttle frames; main/alternate/no view 1917/593/1090.
All 35 named hitter outputs unknown. These counts are not four-person recall
or HOTA/IDF1. A prior 250-frame/25 FPS doubles excerpt had 64 **AI-draft**
boxes on 16 frames; optional neural appearance regressed sampled draft
identity agreement and was not promoted. Source: historical
`DOUBLES_VALIDATION_REPORT.md`, `GENERALIZATION_EVALUATION_REPORT.md`,
`PRODUCTION_READINESS_EXPERIMENT_RESULTS.md`.

Frozen published-reference provenance (Nov5 audit, not newly reverified):

| Prepared source (1280×720, 30 FPS) | Original decode crop / old label-to-clip offset | SHA256 of prepared proxy |
|---|---|---|
| India Open 2022 final, Sen–Loh | [12000,16800) / −12001 | `018df5d81dbb60c692805acf558992554e4a24b29fc8e64ea28fd0857bd1ac49` |
| Denmark Open 2022 semifinal, Lee–Loh | [13500,16800) / −13503 | `d6c1e907ed0a2997f044957ae4a2f520d75af86ce911a72748db6404d72c41e6` |
| Indonesia Masters 2022 men's doubles final | [12000,15600) / −12000 | `dbb07d82af5574d96d4d4363870fe674c9804c6c09733e5c31dce6eb833161e1` |

Historical prepared paths under `data/research/pluggable-pipeline-20261103/`:
`benchmarks/india/prepared-v1`, `benchmarks/denmark/prepared-v2`
(v1 incomplete), `dshuttlenet-v7/prepared-v1`. India/Denmark source CSVs
pin CoachAI commit `45517f7d4cb936b03f3eabf939cc7959d39226fe` and SHA256
`920f5e18885c38a00b2c0d78c84a3942272328ae3d0573bc26f21b358854e49c` /
`2616d6a2fbd3894158754ab2a442d3ccbc8f3d7c2e953739afb9c5091855da8d`.
DShuttleNet publisher v7 shot CSV SHA256
`c5242f8f183ce73142e7f3bbf297f69685360f33ff53bd2619cbdc1cd528b9b2`,
declared CC BY-NC-SA4; separate video/weight/redistribution rights unresolved.
Published human labels do not confer independently human-reviewed local frame
alignment. Keep native12 and frozen doubles D9 taxonomy results separate;
D9 maps block→unknown, cross_net→net_shot, rush→push.
FineBadminton and other exposed references cannot be designated as new blind
test after informing development. Historical `PRODUCTION_ADDITIONAL_DATA_PROVENANCE.md`
and dataset/exposure manifests preserve complete source/crop/binding and rights
records. Independently adjudicated physical labels remain the release gate.

### FineBadminton pinned reference

Dataset `iLearn-Lab/Finebadminton-20K`, revision
`72cae601e08c83ee8ec7e19f8fd7850e9158af7d`, card states Apache-2.0; separate
source-video/training rights and provider human-refinement methodology apply.
Historical `README-finebadminton-reference.md` contains exact download URLs,
converter command and all labelled windows. No re-download or re-review performed.

| Source | Frames @25 FPS, 1280×720 | Anchors / rallies | Video SHA256 | Annotation SHA256 |
|---|---:|---|---|---|
| 0044 | 7577 | 41/4 | `1ac5999828f4d789e246d3cfce2ef0fbd7b647cd4e40326a6629157b368899e7` | `51d940300a7386253f3af63d8b2f15ecc13b48be02b5c4144bc48f7bc74785b1` |
| 0046 | 7616 | 72/7 | `263c7456643f96f37ad5ccc7d04c01c08d201209d49f141997405325709d0a2d` | `0d314ea7c0d963af6f1270850914fb45694cb6c39260981c73e9f893b6adfa08` |

0044 is exposed development. 0046 was historically reserved before tuning
2026-10-28T17:13:21.0189127Z, but later evaluation means it is not a new blind set.
Different matches are not athlete-disjoint; pretrained overlap unknown.
`research.finebadminton_reference` imports with immutable hashes, frame metadata,
session ID and explicit split; defaults draft/diagnostic. Published-review acceptance
sets the provider review flag, not project-independent review. Use
`research.evaluation.benchmark_reference_session` for this specific dataset only,
completed immutable analysis snapshot, `--annotations-dir`, `--data-dir`,
`--session`, `--tolerance-s 0.2`, and a new `--output`.
Five-frame matching is **published hit-anchor agreement**, not verified physical impact;
predicted hitter side derives only from supported finite court-position context, not name
or truth. `finebadminton-reference-map-v1` preserves original taxonomy and unknowns:
explicit smash/net-kill subtypes can map kill to smash/rush; bare kill stays unknown;
cross-court net placement stays distinct from family.

## 4. Reusable reviewed-label protocols

The master §12 describes full cross-component corpus/split/annotation design.
These are practical contract reminders for the existing research tools; run
`--help` to inspect the actual executable schema. Do not treat synthetic samples
or assistant-generated labels as human-review claims. Freeze match grouping,
source/proxy digests, method/threshold/tolerance and model/config before inspection.
Every clip/re-encode of one match belongs in one split; unknown exposure remains
quarantined. Review actual source with predictions hidden. Preserve uncertain or
unobservable properties, exhaustive negative spans, independent second-reviewer
adjudication, original labels and provenance.

- **Shot manifest** (`schema_version: 1`): session_id, media_sha256, timebase
  `canonical_media_seconds`, half-open window_s, status, split, exhaustive,
  review.human_verified and method, shots with time_s, family, player_id (nullable).
  Exhaustively record every physical hit in the window, including practice/ambiguities;
  do not label uncertain occurrence as an exhaustive reviewed negative or infer
  family from outcome. One chronological one-to-one temporal match per contact,
  maximize count then minimize total time error. Record declared tolerance before
  evaluation. Use known_family metrics and eligibility/support, not unknown→unknown
  as correct known-class classification; report both conditional and end-to-end
  contact/family/hitter results and unresolved/missed/spurious observations.
- **Participant episode binding**: separate mapping file with schema_version,
  session_id, media_sha256, exact event_log_sha256, same timebase/window, status,
  review.human_verified, independent_of_shot_labels and exhaustive_for_window.
  Each binding has participant_id, track_id, player_id, start_s, end_s, half-open.
  Inspect source episode evidence independently before viewing predicted contacts;
  separate at track reuse/reset/exit/switch; ambiguous episodes remain unbound.
  Overlapping assignments fail, empty map valid. Accuracy is **conditional** on
  reviewed external binding, not automatic ReID. Use all-labelled-truth and
  resolved-matched denominators together and joint/end-to-end per-person counts.
- **Tracking review**: bind source/proxy SHA256, exact rational FPS, frame dimensions,
  session and half-open frame window; sorted sampled_frames, exhaustive visible in-image
  boxes [x1,y1,x2,y2] on each sample including empty negatives, stable anonymous
  person_id or null where identity unknown. Missing prediction frames count as
  misses. One-to-one IoU localization and global IDTP/IDFP/IDFN assignment over entire
  window, never per-frame identity rebinding; unknown-identity truth can supply box
  support only. Report four-visible support, localization/keys, switches, fragments,
  ambiguous/missing frames and coverage; sparse identity switches are lower bounds.
  Numeric tracker IDs are reusable; require generation and live birth-event provenance.

```sh
source ../gpu-env.sh
.venv/bin/python research/shot_benchmark.py --session SESSION_ID --annotations shots.json --tolerance-s 0.2
.venv/bin/python -m research.participant_benchmark --session SESSION_ID --annotations shots.json --bindings episode-bindings.json --data-dir /path/to/snapshot --tolerance-s 0.2
.venv/bin/python -m research.tracking_benchmark --help
```

Use read-only immutable snapshots; `--allow-draft` is explicit, draft remains ineligible
for independent accuracy, and any human-verification flag is an attestation, not proof.
Machine-only scoring rejects corrected/retracted or unsupported bindings as defined
by each tool. Keep historical matcher and tolerances unchanged; do not use the generic
`evaluate_session.py` default IoU .2 as the historical .5 rally protocol.
Complete original schemas/examples are recoverable from
`shot-annotation-protocol.md`, `participant-annotation-protocol.md`,
`tracking-annotation-protocol.md`, `PRODUCTION_READINESS_ANNOTATION_PROTOCOL.md`.

## 5. Rights, product and production guard evidence

Historical external comparison (static source only, Nov2):
- [jayclim/BadmintonAI](https://github.com/jayclim/BadmintonAI/tree/5c356f05cde0ed90c75316c133e0aba495e5232b):
  own code MIT, model/dataset and dependencies separate.
- [Dinil007/badminton](https://github.com/Dinil007/badminton/tree/1690934989ff3b64e61fcc497518bb652f8d0b5f):
  no license found at inspected snapshot; permission needed for reuse.
- [amramer/Badminton-VisionAI](https://github.com/amramer/Badminton-VisionAI/tree/a17e47251b971aa7fda6d60d0424ffb3887030b6):
  all-rights-reserved restrictions; no commercial/redistribution grant assumed.
- [MS-TCN](https://github.com/yabufarha/ms-tcn) historical source terms MIT **plus
  Commons Clause**, not plain MIT. ActionFormer MIT source is not proof of domain
  weights/data permission, and general action features/stride do not establish
  precise sporting temporal accuracy. RacketVision HF checkpoint listing
  `linfeng302/RacketVision-Models@a3760773233a0988c9605259743fbdd87c59d3a3`
  provided no explicit cardData/license in the old inspection; no checkpoint adopted.
- OSNet optional weight `ce171fe160b3608f5e4c19489774991419be965b1d6f4bdccc4b4cfd2ef95347`
  reviewed as a bounded anonymous appearance cue, not a physical/named identity
  decision; training datasets have research-oriented terms. No raw descriptors
  persisted by that policy. Adapted source and notices remain in the provider's
  vendor dir. All source/code/model/dataset/video/dependency rights are separate.
  Master §20 is the maintained acquisition gate; these historical observations
  are not new legal clearance.

The Nov5 final release software checks recorded 2280 main Python, 458 research,
226 frontend tests and historical integrity 2174/2174; actual isolated 67-frame
product smoke verified six pixel seeks/four downloads. Prior neural-result
product replay retained 32 raw rallies, 248 contacts/strokes and 21 official CSV
rows; not evidence of physical accuracy. Source `PRODUCTION_READINESS_FINAL_REPORT.md`,
`PRODUCTION_READINESS_VALIDATION_MATRIX.md`, `PRODUCTION_PRODUCT_SMOKE_REPORT.md`.
The contemporaneous high-level verdict was **not production-ready**: independent
physical contacts, match-disjoint references, shot/individual accuracy, deployment
GPU/live timing and accepted scoring remained blocked/unvalidated. Final current
validation belongs to the master and latest canonical evidence.

Historical media and evidence fixes: equal-rate headers did not prove CFR, completed
bounded PTS scan found VFR. Old AAC HLS exposed a 323/15360 s image-origin shift;
corrected fixture retained MP4 bytes and passed seek controls, not all-source
VFR/live or old-asset migration. Test7's 179 cache hashes were posthoc, not falsely
backfilled completion-time provenance; future completion receipt binds source,
proxy, codec, frame extents, actual cache hashes and verification after worker close.
Executor and trace generator identities remain separate; old hardcoded epoch frame
119 was removed. The LLM reported-admission guard is not strict billing:
ledger lives outside resettable sessions at `data/llm_budget/<session_id>.sqlite`,
so backup/restore/delete policies must retain it; prior usage unknown, one response
can overshoot due unknown input, uncertain usage blocks further admission.
Strict mode requires provider-verified input bound and output/retry contract;
native adapters do not attest it. Preserve owner/source and failed evidence.
Original detail: `PRODUCTION_MEDIA_COMPATIBILITY_REPORT.md`,
`PRODUCTION_CACHE_COMPLETION_PROVENANCE_REPORT.md`,
`PRODUCTION_LLM_BUDGET_REPORT.md`.

## 6. Local benchmark collection and prior artifact retention

The older sequential protocol remains in the sibling workspace
`../sequential-benchmark-20261106/PROTOCOL.md` relative to the repository root
(or its original local collection symlink). Source folder
[Drive](https://drive.google.com/drive/folders/1XxAJXTE0cfKZRDSVPfKp9cB0QPcq9fsr);
eight completed Tests 1/2/3/4/6/7/9/10; Test5 has no supplied paired reference,
Test8 absent from evaluated collection. The experiment profile was frozen before
Test3; no annotations entered inference. All failed/partial receipts remain explicit.

At the user's Nov11 request four **external historical artifact directories**
were retired: `pipeline-repair-runs-20261105`, `test2-runs-20261105`,
`production-readiness-runs-20261105`, `backups`. Large caches/databases/staged
models/frames and auxiliary evidence were deleted then; no present-day report
may treat those locations as intact. Preserved compact primary predictions,
events, logs, metadata, executed-source snapshots, completion/evaluation and
publication receipts, and old timestamp-helper source reside under
`../../sequential-benchmark-20261106/retired-artifact-records-20261111/`
(relative to this document). Its `preservation_manifest.json`, `deletion_receipt.json`
and inventories record hashes, explicit losses and reclaimed space. Six
historical Git states recorded under local `refs/archive/retired-backups-20261111/`
are archive refs, not active worktrees. Test1/2 retained canonical proxy paths
`data/benchmarking/test1/retained_historical_proxy.mp4` and
`data/benchmarking/test2/retained_historical_proxy.mp4`; all eight older
canonical analysis media links existed when the research cleanup began.
Full original Test1/7 retained; working originals for 2/3/4/6/9/10 had already
been removed after artifact verification. Newer validation retention applies
separately (see canonical validation index), not as proof that older originals
or every cache remain.

The former `test_video_benchmarks/` local view linked source annotations, selected
complete runs, diagnostics, individual results and retained videos. Its 131
convenience symlinks were removed on 4 December without following their targets.
The untouched local `collection_manifest.json`, `collection_validation.json`,
`media_inventory.json` and new retired-link index now live with the
[historical structured evidence](../evaluation/ground_truth_validation/historical_research_evidence/).
The receipts describe the prior layout/hash checks, not new current-state
validation. Document-copy destinations and duplicate data copies were retired,
not unique evaluation records.
Retrieve exact original copy, including original rebased links, from the Git revision
above. September contribution-map and literature/product-vision work also remains
in that Git history as original authored material; it is not a current implementation
contract or measured model evaluation.
