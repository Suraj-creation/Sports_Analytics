# Research consolidation and pipeline improvement — 3–4 December 2026

## 4 December — second, definitive cleanup

The user correctly identified that the first pass retained too many executable
experiment scripts and historical specifications. The second pass separates
maintained evaluation tools from retired experiments, rather than moving the
entire old research folder elsewhere. **`research/` now contains exactly four
Markdown files, zero Python files, zero subdirectories and zero symlinks.**

| Category | Original tracked research tree at `b43e06a` | Current disposition |
|---|---:|---|
| Markdown | 171 | 170 old documents retired; master maintained, historical evidence synthesized, navigation and this register (4 Markdown total) |
| Python | 161 | 87 obsolete Python scripts/tests retired (75 scripts + 12 tests of retired tools); 40 reusable evaluation tools and 33 associated regression modules moved; single empty/version-only workspace package marker moved |
| Structured tracked evidence | 10 JSON | Byte-identical in `evaluation/ground_truth_validation/historical_research_evidence/`, exact ignore exceptions preserve versionability |
| Other tracked files | HTML, TSX, TOML, .gitignore | Obsolete HTML/TSX experiment UI and old collection ignore file retired; workspace declaration moved |
| Local convenience view | 131 symlinks | Unlinked only, not their targets; previous target inventory preserved locally |
| Local raw data | One CSV, three collection receipts, eleven duplicate CSV/JSON/HTML copies | Unique local data and receipts moved byte-for-byte; 11 duplicates verified and removed (original exact HTML recoverable from Git) |

**No application production module imports `research`**. The Python files were
mostly one-off experiments, diagnostics and reproduction helpers, not runtime
pipeline components. A subset was genuinely called by the benchmark harness,
annotation validator, source/codec completion guards and tests. Those were
relocated to `evaluation/tools/`, with reusable tests in `tests/evaluation/`;
imports, CLI paths, root resolution and current source receipts were updated.
The historical Test01/Test02/pre-Test03 experiment protocols remain frozen;
to replay an original receipt, restore its exact producer/tool snapshots rather
than silently changing source binding or reusing a newer binary. See the
[maintained evaluation commands](../evaluation/README.md).

The old `bai-research` workspace member had no actual runtime implementation
beyond a version marker and its two advertised console entry points referenced
nonexistent modules. Its evaluation-only dependency metadata and marker moved
into `evaluation/`; stale entry points were removed. The same package/dependency
versions remain locked (only its editable location changed). Offline lock
check passed without syncing or replacing the existing GPU environment.

Integration found a real pre-existing evaluator defect: the live pipeline writes
cache codec26 while the completion catalogue accepted only 20–25. The maintained
normal path now explicitly accepts 26 and invokes the native diagnostic decoder;
future codec27, malformed frames, mismatched bound source/model/FPS, and false
historical policy remain rejected. Older recorded catalogue versions retain
exact verification; the historical codec21-only recovery gate and old worker
receipt path remain unchanged. This is evaluator compatibility, not a change to
production pipeline output. The external-reference report now contains the exact
necessary metric/fold functions previously imported from a frozen local helper;
AST-equivalence is tested (new import/digest names and explicit zip default only),
archived helper hash remains checked, and new receipts name actual evaluator and
matcher source hashes. No metric arithmetic or label population was changed.

### Validation for the second pass

- **897 passed, 10 skipped** in the final combined evaluation/benchmarking,
  affected engine-test and annotation-validation regression (14.06 seconds).
  Skips explicitly require unavailable source-bound completed-run fixtures;
  no actual video/GPU model inference was started. These counts are separate
  from, and partially overlap, the earlier 3 December platform suites below.
- 103 focused native-codec/legacy-receipt controls, 42 external-reference
  metric/provenance controls, all included in the broad pass where applicable.
- Ruff for relocated tools/tests and affected test callers, `git diff --check`,
  and `UV_CACHE_DIR=/tmp/sport-analytics-uv-check-cache uv lock --check --offline`
  passed. No model weights, default configuration, production implementation
  or old evaluation metrics were changed in this second pass.

Full exact migration/retirement inventory is in §8. The original 3 December
engineering report below deliberately retains its then-current counts and
validation status as a historical change receipt; the four-document layout and
second-pass counts above supersede its earlier retention choices.

---

## 3 December — original engineering and first-pass cleanup receipt

## 1. Outcome and engineering intention

The repository started clean on `main`, `b43e06a06e722a4b4b2b24225d159f07c4caaf15`.
This change is a research consolidation and focused engineering pass, not a new
architecture, model-selection exercise or production-readiness declaration.
We followed `AGENTS.md`, `CODEX.md` and `CLAUDE.md`: one replaceable pipeline,
explicit component contracts, generic engine vs sport-owned interpretation,
canonical timeline, source provenance, independent observations vs carried
state, first-class singles/doubles and honest unknowns. No new weights,
dependencies, event thresholds, model cadence or default profiles were introduced.

The research folder contained a mixture of historical matrices, duplicate
reports, current-sounding specifications frozen to old revisions, experiment
plans, causal investigations and executable reproduction tools. These are not
equivalent. We have **one maintained technical audit** and an index into the
unchanged evaluation evidence. The old planning and diagnostic narratives
were read against later implemented changes; their reusable findings were
absorbed into the index/current audit, their superseded copies removed. The
code improvements target verified evidence and cost problems, not the easiest
way of fitting the legacy rally tables.

| Outcome | Result |
|---|---|
| Retired top-level research narratives | 30 (29 superseded diagnostic/planning files, plus the superseded 6 November technical report) |
| Retired duplicate collection reports | 77 (two exact historical copies remain at paths cited by external evaluation evidence) |
| Total deleted | **107 tracked Markdown files, 124,749 lines in the deleted files** |
| Generated research caches | Removed 113 pre-existing ignored `.pyc` files from three `__pycache__` directories, and five regenerated during tests; no executable source or evidence was removed. Removed the untracked test-generated `:memory:.ses` sidecar. |
| Retained evidence | All original annotation/reference data, CSV/JSON results, aggregate/per-video matrices, actual resource observations, source/model/config hashes, tool scripts and test harnesses, raw/local linked run evidence and protocols/rights records |
| Active research documentation | [Research index](README.md), [master technical audit / current component matrix](BADMINTON_ANALYTICS_COMPREHENSIVE_TECHNICAL_AUDIT_AND_MODEL_EVALUATION.md), this change register |
| Existing source/evidence | No session/model/raw-video deletion, no recoding historical predictions/metrics, no reanalysis or modification of external artifact receipts; no dependency synchronization or published deployment |

The 107 names are listed explicitly in §7. Every removed report is recoverable
from the existing baseline Git revision; these were working-tree deletions, not
history rewriting. The November collection receipts refer to the old layout;
do not treat their original report hashes as a promise that duplicate paths
still exist. Preserve them instead of changing historical receipts to match
the new directory layout.

## 2. Which documents are now authoritative?

- **[Comprehensive technical audit and model evaluation](BADMINTON_ANALYTICS_COMPREHENSIVE_TECHNICAL_AUDIT_AND_MODEL_EVALUATION.md).** Updated dated living supplement covers all 34 component IDs, configuration and actual execution distinctions, input/output/dependency and failure semantics, historical component host-wall timing, model memory/compute/power scopes, latest per-video metrics, and the changes made here. Original November 10 technical measurements, model comparison matrices, licensing evidence and detailed specs are retained rather than rewritten.
- **[Current validation index](../evaluation/ground_truth_validation/reports/CURRENT_VALIDATION_INDEX.md)** and [consolidated results v2](../evaluation/ground_truth_validation/reports/CONSOLIDATED_EVALUATION_ALL_RESULTS_20261113_v2.md): original results for Tests 1, 2, 3, 4, 6, 7, 9 and 10; Tests 5/8 intentionally excluded. Separate reference families, source revisions, timing scopes, missing labels, retry and completion. All result reports in `evaluation/` remain intact.
- **[First-principles evaluation and diagnosis specification](../evaluation/ground_truth_validation/reports/EVALUATION_FROM_FIRST_PRINCIPLES_AND_DIAGNOSIS_SPEC.md)**: preserved, including frame/FPS/timestamps/pixels; all six actual Test 10 files and field examples; chunks/windows/batches and CPU/GPU; TP/FP/FN, IoU, matching/tolerances, precision/recall/F1, boundary/coordinate calculations; diagnosis, resolved defects and limits. Keep this intact for beginners and for fixing the right cause.
- **[Historical live-app validation](../docs/architecture/single-video-end-to-end-validation-20261113-v1.md)** and [residual register](../docs/architecture/single-video-residual-issues-20261113.json): controlled software/performance evidence and unresolved accuracy. These are historical experiment receipts, not duplicate maintained specifications.
- **[Research index](README.md)** maps the retained Test1–10, performance, doubles, component, licensing, data-provenance and validation documents to their evidence; it also summarizes findings of retired diagnostics and lists successor material. Reproduction programs and research tests were deliberately retained: deleting a program solely because it is not shipped in the runtime would sever the measurement provenance of a preserved matrix.

The 6 November `CURRENT_BADMINTON_PIPELINE_TECHNICAL_REPORT.md` had a dated,
earlier source/power and baseline inventory already superseded by the much
stronger November 10 audit. Its exact historical text and hashes are retained
at the baseline revision; its unique older selected-arm Test1 timing/memory
figures are identified in the master supplement. Root `README.md` now links
the engineering contract, master audit, evaluation guide and this report.

## 3. Diagnoses and what improved

### A. Generic decoded/perception timeline contract (modularity and resilience)

**Problem.** The host protocol allowed plugin-owned payloads; an existing
valid mapping-based lifecycle test plugin returned `{start, end}`. However,
tracing in `_analyse` dereferenced `p.start` and `p.end`, causing that plugin
to fail. The previous range guard also ran *after* `sport.ingest`, allowing a
malformed chunk to affect the event ledger before rejection. It did not check
the start, fresh exact decoded end, or interior short segments. Seek preview
and EOF track publication used nominal segment length rather than actual
inclusive bounds. This is an engine defect, not a badminton detection problem.

**Change.** Define the existing boundary explicitly: record attributes or
mapping keys with integer inclusive `start/end`; fresh output must cover the
decoded chunk exactly; unavailable observations belong in that interval.
Validate bounds before caching/ingesting/publishing and validate existing
stateless cached ranges before reuse (invalid cache is recomputed). Require
full known non-final segments and check monotonic contiguous ranges; use actual
range for preview, progress, final flush. Do not introduce a sport import,
additional decode for valid cache hits, or a second scheduler. Sequential
perception still never consumes preview/cache state in lieu of chronological
provider execution. Existing plugin cache identity/provenance checks still
apply; partial cached final intervals are validated against segment bounds,
not independently re-decoded to prove pixel content.

Media preparation now also checks that a nominally successful writer actually
produced at least one segment and a complete HLS playlist. Previously empty
output could leave its first-segment wait running indefinitely, or a missing
ENDLIST could leave analysis waiting after writer exit. Empty completed
analysis cannot report success. This is a source-confirmed operational
failure mode, distinct from the historical Test10 count deadline.

**Validation.** Negative controls: shifted starts, invalid/boolean/inverted or
too-long bounds, short interior cache result, invalid fresh clipped result
must not write a cache/ingest; correct record/mapping final results; actual
partial seek range and final track flush. Non-badminton machine-sensor host
integration verifies registry substitution and configuration-based cache
rejection. Tested existing lifecycle with real synthetic media in CPU runtime.
Additional controls reject a successful encoder exit without HLS, empty
completed analysis and a growing playlist with a short interior interval.
Fresh physical metrics and E2E speed impact remain unmeasured.

### B. Use the same TrackNet model with less CPU work and scratch memory

**Problem.** Historical run06 profile shows 75 shuttle preprocess scopes
with total 23.928 s, p50 194.522 ms and p95 938.933 ms, but only 14.663 s
total for 149 shuttle forward batches. Not all preprocess time is median
work; profiling points to CPU preprocessing as worth examining. In
`BackgroundModel`, recomputing the median used `np.median(np.stack(dq), axis=0)`
then converted to uint8, allocating big full frame stacks and performing
strided temporal order-statistic work. For 120 stored 512×288 RGB frames
that is expensive even though the result is the same small image.

**Change.** Exact 16-row tiled temporal uint8 order statistics. Each tile
creates contiguous pixel-time storage, sorts only that bounded scratch,
selects the middle order statistic for odd populations, and computes the
floor of the mean of both middle uint8 values with widened uint16 for even
populations. Explicit nonempty matching RGB uint8 shape checks; no mutation
to reservoir frames, shot grouping, sampling/refresh history, window batching,
preprocess convention, detector thresholds, checkpoint or prediction policy.
This is an implementation-level memory/CPU improvement, not a model swap.

**Measured synthetic CPU operation** (NumPy 2.5.3, existing venv):

| Input population (288×512×3 uint8) | Old median ms | New median ms | Speed ratio | Old peak tracked scratch MiB | New peak MiB | Byte parity |
|---:|---:|---:|---:|---:|---:|---|
| 20 | 141.23 | 101.57 | 1.39× | 20.31 | 1.47 | equal |
| 120 | 848.68 | 282.45 | 3.00× | 104.69 | 6.16 | equal |

Reproduction method: `rng=np.random.default_rng(223)`; create 120 arrays by
`rng.integers(0,256,(288,512,3),dtype=np.uint8)`. Compare
`np.median(np.stack(deque(frames[:n])),axis=0).astype(np.uint8)` with
`_median_background(deque(frames[:n]))`, warm-up parity first, five timed
pairs with alternating method order and equality outside timing; report
median using `time.perf_counter`. Measure scratch separately with one
operation per `tracemalloc.start/get_traced_memory/stop` (MiB). The new
timed implementation preceded its final inexpensive storage-validation guard.
Raw 20 old ms: 137.13, 141.23, 169.97, 139.27, 148.24; new: 101.16,
100.51, 103.66, 101.57, 102.39. Raw 120 old: 843.20, 848.68, 858.55,
841.20, 850.24; new: 280.92, 277.67, 285.06, 283.24, 282.45.

This shows exact tested pixels and local operation cost. The tracked allocation
is not total RSS, VRAM, energy or steady-state memory of the entire analysis
pipeline. No real-video before/after gain or power reduction is asserted.

### C. Preserve detector-probe diagnostics without running inference twice

**Problem.** In the optional foreground/layout pipeline, a current detector
probe may be reused for ordered tracking instead of repeatedly detecting the
same image. Diagnostics were configured *after* that probe. A subsequent
`set_diagnostics` could clear the detector's last summary, leaving missing
or stale raw-query evidence even though the boxes themselves were correctly
reused. This compromises root-cause analysis of missed players/scene barriers.

**Change.** Configure the diagnostic selection before the actual probe. Capture
a detached, bounded snapshot keyed to its existing source-bound frame/probe
identity and pass it through ordered tracking instead of reading mutable
provider-last-call state. Snapshot is optional and excluded from semantic
probe equality/hash; it neither changes boxes nor votes for scene layout.
One detector forward, no new cadence, same confidence/ROI/format logic and
existing frame diagnostic representation. Regression exercises selected vs
unselected probes, two/four persons, cut/reconfigure and detached evidence,
and actual ordering through barrier/no-barrier integration. This improves
reviewability, not labelled detector AP or identity accuracy.

### D. Fresh-source participant motion and faster temporal bracket evaluation

**Problem.** The rally motion guard checked pose cadence/shape, but not
`ParticipantSnapshot.pose_frame_idx`. A scheduled tick could make old,
future-stamped or unstamped coordinates look like a fresh movement observation.
This contradicted prior fixes in contact and temporal observation consumers.
The same guard repeatedly scanned overlapping candidate brackets ending at the
same frame, redundantly checking episode/geometry and joint continuity.

**Change.** Require exact scheduled frame/source stamp for pose motion. A
current pose on a carried box remains a possible current image observation
under the existing gates; independently current matched detector boxes still
provide motion support. Missing evidence is unknown, not no movement. Replace
repeated suffix rescans with a single backward pass maintaining valid episode
and detector continuity and supported joints across each scheduled stamp.
Preserve player/birth/observation identity, court provenance, cadence, cuts,
minimum bracket span and displacement thresholds. Do not label movement or
open a rally on unsupported stale pose.

**Validation.** Seven new stale/future/missing pose controls first failed on
old code; corrected controls include two/four episodes, intermediate scheduled
stamp and independent box evidence. Compared optimized code with the previous
bracket algorithm *after applying only the exact-stamp fix* (not raw baseline)
on 6,000 generated checks: all 2,946 unknown, 1,980 true and 1,074 false
results agreed exactly. Generation seed 112026: 150 40-frame windows,
alternating two/four participants, cycling 15/30/60 FPS; vary fresh/matched
detector flags, stride 0/1/2/3, joint support/stamps, missing pose/person and
occasional context break. Both algorithms use the same `participant_window`.

| Synthetic workload | Corrected old median ms | New median ms | Speed ratio |
|---|---:|---:|---:|
| Four-person stationary, 30 FPS, 160 motion checks | 511.774 | 216.361 | 2.37× |
| Four-person stationary, 60 FPS, 160 motion checks | 997.399 | 301.202 | 3.31× |

Five paired timings with alternating order, each pair same 40-frame window
queried four times, identical output lists. This is an algorithm-local CPU
benchmark in a synthetic workload. Physical rally segmentation generalization,
full pipeline latency and energy are not established by this comparison.

### E. Contact context at the common semantic boundary and replay safety

**Problem.** A replaceable contact provider could emit an ineligible contact
from a known replay/non-main/invalid context or outside its requested interval.
Built-in detection suppresses these cases, but the common semantic consumer
did not independently guard them: synthetic singles and doubles generated
invalid frame 85 contacts in the event ledger and potentially a false rally
start. Offline FSM helper also processed a replay contact before the replay
boundary, reopening a retained gap (the reproduced old interval ended 109
instead of 99). The host/domain separation should not trust a substitute provider
to change analysis context authority.

**Change.** Admit hypotheses through the shared `BadmintonMatchEngine` selection
and temporal-view validity guard before constructing semantic evidence or
advancing the FSM. Trace the excluded candidate count. Preserve raw perception
and evidence; no invented winner/actor or modified view classification. Order
offline replay handling before contact callback, preserving original retained
gap end. Positive and negative controls for singles/doubles and out-of-window
provider candidates. Schema remains compatible. This addresses context leakage,
not the unsolved production issue of detecting all replays accurately.

### F. Versioning and reproducibility

Tracking provider version 6→7 (optional layout-probe diagnostic snapshot);
shuttle provider 2→3 (exact bounded median implementation). The declared
implementation identities change, not weights or output tensor schema.
Evidence-tracklets rally provider version 4→5 and evidence-v2 rally provider
5→6 declare the exact-source participant-motion contract. Badminton pipeline
version 10→11 captures common semantic admission changes. Cache fingerprints
include component metadata; historical codec packets remain diagnostic-readable
under the existing codec 26 compatibility rules, not silently reusable as
fresh state. Regression expectations for previously stale codec and tracking
version assertions have been synchronized, not made less strict.

## 4. Exact changed code files

Production changes (relative to repository root):

| File | What changed |
|---|---|
| `engine/src/bai_engine/runtime/runner.py` | Shared segment-range normalization and validation, fresh decode parity, stale-cache range rejection, contiguous ingestion, actual seek/EOF bounds, generic mapping trace compatibility, complete nonempty HLS preparation guard and no empty success. |
| `engine/src/bai_engine/sport.py` | Document plugin payload's inclusive canonical interval contract, mapping/record support and sequential-state behavior. |
| `sports/badminton/src/bai_badminton/perception/tracknet.py` | Exact tiled median, shape/dtype guards, shared seed/refresh implementation. |
| `sports/badminton/src/bai_badminton/perception/pipeline.py` | Set the chosen frame diagnostics before the detector/layout probe. |
| `sports/badminton/src/bai_badminton/perception/players.py` | Optional bounded detached probe diagnostic, use the exact summary at reuse; exclude from semantic identity. |
| `sports/badminton/src/bai_badminton/perception/components.py` | Register bumped tracking/shuttle implementation contract and diagnostic/background declarations, unchanged artifacts/schema. |
| `sports/badminton/src/bai_badminton/events/rally_motion.py` | Exact pose-source stamp plus linear suffix validation for motion brackets. |
| `sports/badminton/src/bai_badminton/events/rally_fsm.py` | Offline helper rejects replay contact before processing replay boundary. |
| `sports/badminton/src/bai_badminton/engine.py` | Common canonical/context-valid contact selection before semantic processing; trace excluded hypotheses. |
| `sports/badminton/src/bai_badminton/components.py` | Bump evidence rally provider versions and declare source-stamped motion evidence. |
| `sports/badminton/src/bai_badminton/plugin.py` | Pipeline version 11 reflects new semantic contract. |

Regression tests (relative to repository root):

| File | Purpose |
|---|---|
| `engine/tests/test_partial_segment_progress.py` | Record/mapping final interval, rejection before mutation, track publication bounds, empty completion and noncontiguous growing playlist controls. |
| `engine/tests/test_runtime_stop_integrity.py` | Writer returning without a complete playlist must terminate failed rather than wait indefinitely. |
| `engine/tests/test_sequential_perception.py` | Actual decoded-frame fixture, invalid cache/fresh interval, stateless partial preview and stateful sequencing. |
| `sports/badminton/tests/test_tracknet_background_retention.py` | Old/new exact median across odd/even/reservoir histories and invalid storage; retain existing cache/window behavior. |
| `sports/badminton/tests/test_player_scene_probe.py` | Detached exact-source diagnostic across 2/4 persons, reset/selection; semantic equality. |
| `sports/badminton/tests/test_content_pipeline_integration.py` | Diagnostic configuration precedes sole detector call; probe reuse/barrier controls. |
| `sports/badminton/tests/test_player_tracker_birth_activation.py` | Exact new tracking provider metadata; preserve existing birth/ownership policy assertions. |
| `sports/badminton/tests/test_associated_shuttle_consumers_v3.py` | Repair stale test's codec 25 expectation to the already-existing 26, retain raw-vs-selected evidence assertions. |
| `sports/badminton/tests/test_rally_motion_evidence.py` | Stale, missing, future and intermediate pose stamps; fresh boxes/pose and two/four-person controls. |
| `sports/badminton/tests/test_rally_temporal_correctness.py` | Replay gap must not reopen or change true boundary. |
| `sports/badminton/tests/test_streaming_contact_integrity.py` | Replacement provider's excluded context/window rejection and fresh positives. |
| `sports/badminton/tests/test_singles_contact_fusion.py` | Truthful same-view temporal context for mocked contact-window controls. |
| `sports/badminton/tests/test_doubles_contact_fusion.py` | Truthful same-view temporal context for mocked four-episode controls. |
| `sports/badminton/tests/test_analytics_integrity.py` | Repair pre-existing stale synthetic spatial fixtures with current matched detection, camera context and observed episode provenance; verify missing context/episode/detector evidence still withholds movement. |
| `sports/badminton/tests/test_plugin_analytics.py` | Pre-existing fixture lacked required camera/player context and matched episode evidence. Add valid stamps and negative cache-refresh control when context is removed. |
| `sports/badminton/tests/test_racket_pipeline.py` | Pre-existing retained-racket fixture lacked exact source frame; use a nonzero-origin canonical window and prove stale/unstamped observations are excluded. |
| `sports/badminton/tests/test_engine.py` | Pre-existing synthetic service fixture omitted timestamps on genuinely generated current joints, so strict gates yielded no services in both HEAD/current. Add real synthetic canonical stamps; require eight estimated services and negative unstamped-pose abstention; preserve scoring and unknown movement. |

Documentation modified/added: `README.md`, `research/README.md`,
`research/test_video_benchmarks/README.md`,
`research/BADMINTON_ANALYTICS_COMPREHENSIVE_TECHNICAL_AUDIT_AND_MODEL_EVALUATION.md`,
and this report. No production YAML, manifest, model bytes, annotation or
historical result JSON/CSV changed.

## 5. Validation and limitations

Run in the existing `.venv` after sourcing `../gpu-env.sh` (no dependency
updates). `nvidia-smi` could not communicate with the NVIDIA driver in the
available environment, so inference/profile re-benchmarking was not attempted.
The following successful scopes are synthetic/software and may overlap;
do not sum them as unique tests:

| Check | Result |
|---|---|
| Generic engine focused lifecycle, trace, partial, cache and independent plugin controls | 39 passed in 5.37 s |
| Entire generic engine suite, final source, `-m 'not gpu and not network and not slow' -p no:cacheprovider` | **421 passed in 21.26 s** |
| Perception focused ten-module regression | 160 passed in 11.79 s |
| Perception component metadata/selection/declarations | 40 passed in 1.83 s |
| Associated shuttle regressions | 14 passed in 1.51 s |
| Temporal/domain/rally/contact/plugin/unknown-format/association control suite | 444 passed in 11.90 s |
| Spatial analytics fixture and unavailable-evidence controls | 21 passed in 1.03 s |
| Live analytics/racket fixture and evidence freshness | 13 passed in 3.33 s |
| Synthetic match engine (including eight estimated serves and unstamped negative) | 15 passed in 21.08 s |
| Entire badminton suite, final source, `-m 'not gpu and not network and not slow' -p no:cacheprovider` | **2,438 passed, 1 skipped in 185.22 s** (optional source-bound selected-video fixture never downloaded by tests) |
| Root benchmark harness (`tests/benchmarking`), same marker selection | **77 passed in 1.05 s** |
| Research integrity | 106 agent-retired files compared with baseline bytes; 77 duplicate receipts verified; all 11 raw-data copy hashes and 8 canonical video links verified; both new research indexes' relative links valid. 107th deletion was the clean baseline's superseded technical report. |
| Changed Python files lint and whitespace | Ruff and `git diff --check` pass |

Initial broad badminton suite (before correcting already-stale synthetic
contracts) reported 2,426 passed, one skipped and six failures. The failures
were confirmed against unchanged baseline logic or exact HEAD execution: three
spatial fixtures, one live spatial fixture, one racket fixture and the synthetic
serve fixture. Existing production evidence gates were not weakened. The
follow-up fixture changes provide only genuinely generated evidence; targeted
negative controls establish abstentions remain intact. The final complete
CPU-scoped engine, badminton and root benchmarking suites total **2,936 passed,
one optional skip**, with no failures in those non-overlapping suites. The
focused sub-suites above overlap with these totals.

API/agent integration validation is **incomplete**, not a pass. The broader
API/agents attempt was interrupted after six tests progressed and a subsequent
test stalled; the narrower API selection also stalled before its first result.
A single `test_api.py::test_health_and_auth_disabled` retry with
`-o faulthandler_timeout=20` under a 40-second deadline timed out in Starlette/
AnyIO `TestClient.__enter__`, waiting for the event-loop portal. No cause was
proven and no API/agent startup code or environment dependencies were changed
to manufacture a pass. Hosted frontend/live-app regression remains unrun in
this cleanup. Historical November release evidence is retained separately.

This is not a claim about real-video
inference, broad VFR cameras, independent labelled accuracy, concurrent sessions,
deployment, or a new latency/power baseline.

## 6. What is still lacking and what to do next

| Priority | Remaining issue | Defensible next measurement/acceptance |
|---|---|---|
| P0 | Throughput remains sub-real-time; most full-pipeline energy and per-stage memory NR | Replay same exact source/profile/checkpoints on existing verified GPU environment. Compare old/new fresh runs including all frames, cached raw/selected evidence, events/coverage, p95/p99 latency/confirmation and queue delay, board power/RSS/VRAM and joules per source minute. No threshold/cadence change during this comparison. |
| P1 | Sparse or wrong shuttle observations, tiny blurred objects, adjacent courts/static aliases | Independent visibility/location and negative labels; evaluate raw peak, selected/abstained alternatives, association, gaps/cuts and downstream impact. Compare pinned candidates only with equal evidence and licensing review. |
| P1 | Participant/physical four-player identity and partial court geometry | Source-bound reviewed persistent IDs and court correspondences; measure detection/re-ID/episode continuity, stable team/roster evidence across occlusion and end changes; preserve unknowns. |
| P1 | Contact/shot/rally coverage | Independent contact timings, actor/team and shot classes including negatives; distinguish physical reliability from numerical candidates, preserve unknown strokes and short/long exchanges. Do not lower thresholds to fit approximate 15 exchanges from the one amateur video. |
| P1 | Accepted score/winner and named analytics | Reviewed score/terminal ownership and legal score transitions across positive scoreboard, replay, doubles and unknown cases. Only accepted points enter official scores and aggregate analytics. |
| P2 | Evaluation robustness and live-service resilience | Match-disjoint labels, repeatable fixture/camera coverage and fault/long-video/concurrent queue tests; measure tail latency and power under sustained load. True live acquisition and proposed second opinion models remain nonoperational until tested. |

The strongest previously saved single-video live workflow still took 648.574 s
for ~149 s of 30 FPS footage, with two unofficial candidates, ten unknown
strokes and no accepted points. The larger historical matrix measures reference
interval agreement, not automatic umpire accuracy. These facts justify
targeted engineering and label/model evaluation — not a production sign-off.
The current work delivers safer boundaries and reduced avoidable algorithmic
work without silently sacrificing hard frames or changing evidence definitions.

## 7. Exact deletion register

All paths in the following list are relative to the repository root. Retrieve
an exact original file with `git show b43e06a:<path>` in the repository, or
inspect the current deletions with `git diff --name-only --diff-filter=D -- research`.
The top-level retirement reasons and successor evidence are mapped by name in
the [research index](README.md#historical-report-retrieval-and-retirement).
Collection duplicates are classified by directory and original report name;
where the original top-level narrative was also retired, Git retains both forms.


### Top-level superseded specifications and diagnostics (30)

- `research/AGENT_ORCHESTRATION_AUDIT.md`
- `research/CODEBASE_CLEANUP_REVIEW.md`
- `research/CURRENT_BADMINTON_PIPELINE_TECHNICAL_REPORT.md`
- `research/NEXT_SESSION_HANDOFF.md`
- `research/PIPELINE_REPAIR_PLAN.md`
- `research/PRODUCTION_CALIBRATION_SAVE_REPORT.md`
- `research/PRODUCTION_LLM_BUDGET_CANDIDATE.md`
- `research/PRODUCTION_LLM_BUDGET_FEASIBILITY.md`
- `research/PRODUCTION_READINESS_AUDIT.md`
- `research/PRODUCTION_READINESS_ROADMAP.md`
- `research/PRODUCTION_TEMPORAL_ISSUE_RECOMMENDATIONS.md`
- `research/contact_event_audit.md`
- `research/contact_event_experiments.md`
- `research/implementation_roadmap.md`
- `research/improvement_strategy.md`
- `research/modularity_and_reliability_plan.md`
- `research/next_contact_scene_perception_findings.md`
- `research/next_evidence_tooling_review.md`
- `research/next_session_experiment_plan.md`
- `research/next_session_initial_audit.md`
- `research/next_session_root_cause_report.md`
- `research/player_court_pose_audit.md`
- `research/player_tracking_experiments.md`
- `research/production_architecture_audit.md`
- `research/rally_failure_taxonomy.md`
- `research/rally_segmentation_audit.md`
- `research/remaining_failure_review.md`
- `research/root_cause_analysis.md`
- `research/shuttle_perception_audit.md`
- `research/temporal_alignment_tests.md`

### Redundant benchmark-collection report copies (77)

- `research/test_video_benchmarks/reports/consolidated/COMPREHENSIVE_EIGHT_VIDEO_GROUND_TRUTH_EVALUATION.md`
- `research/test_video_benchmarks/reports/consolidated/CONSOLIDATED_SEQUENTIAL_BENCHMARK_REPORT.md`
- `research/test_video_benchmarks/reports/consolidated/SEQUENTIAL_BENCHMARK_INDEX.md`
- `research/test_video_benchmarks/reports/consolidated/TEST1_TEST2_COMPARISON.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/AGENT_ORCHESTRATION_AUDIT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/ANALYTICS_CHECKPOINT_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/CODEBASE_CLEANUP_REVIEW.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/CURRENT_BADMINTON_PIPELINE_TECHNICAL_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/DOUBLES_VALIDATION_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/GENERALIZATION_EVALUATION_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/GPU_PERFORMANCE_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PIPELINE_COMPONENT_VALIDATION.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PIPELINE_GENERALIZATION_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PIPELINE_PERFORMANCE_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PIPELINE_REPAIR_IMPLEMENTATION_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PIPELINE_REPAIR_PLAN.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_ADDITIONAL_DATA_PROVENANCE.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_BOUNDARY_REVIEW.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_CACHE_COMPLETION_PROVENANCE_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_CALIBRATION_SAVE_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_COMPONENT_INVENTORY.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_CONTACT_ASSOCIATION_REVIEW.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_CONTACT_SHOT_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_MEDIA_COMPATIBILITY_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_PRODUCT_SMOKE_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_READINESS_ANNOTATION_PROTOCOL.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_READINESS_AUDIT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_READINESS_EXPERIMENT_RESULTS.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_READINESS_FINAL_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_READINESS_ROADMAP.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_READINESS_VALIDATION_MATRIX.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_RELEASE_INDEPENDENT_REVIEW.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_SCENE_REPORT.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PRODUCTION_TEMPORAL_ISSUE_RECOMMENDATIONS.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/participant-annotation-protocol.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/shot-annotation-protocol.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/tracking-annotation-protocol.md`
- `research/test_video_benchmarks/reports/test_01_investigation/NEXT_SESSION_HANDOFF.md`
- `research/test_video_benchmarks/reports/test_01_investigation/benchmark_audit.md`
- `research/test_video_benchmarks/reports/test_01_investigation/component_test_report.md`
- `research/test_video_benchmarks/reports/test_01_investigation/contact_event_audit.md`
- `research/test_video_benchmarks/reports/test_01_investigation/contact_event_experiments.md`
- `research/test_video_benchmarks/reports/test_01_investigation/experiment_matrix.md`
- `research/test_video_benchmarks/reports/test_01_investigation/final_benchmark_report.md`
- `research/test_video_benchmarks/reports/test_01_investigation/implementation_roadmap.md`
- `research/test_video_benchmarks/reports/test_01_investigation/improvement_strategy.md`
- `research/test_video_benchmarks/reports/test_01_investigation/modularity_and_reliability_plan.md`
- `research/test_video_benchmarks/reports/test_01_investigation/next_contact_scene_perception_findings.md`
- `research/test_video_benchmarks/reports/test_01_investigation/next_contact_scene_report.md`
- `research/test_video_benchmarks/reports/test_01_investigation/next_evidence_tooling_review.md`
- `research/test_video_benchmarks/reports/test_01_investigation/next_session_experiment_plan.md`
- `research/test_video_benchmarks/reports/test_01_investigation/next_session_final_report.md`
- `research/test_video_benchmarks/reports/test_01_investigation/next_session_initial_audit.md`
- `research/test_video_benchmarks/reports/test_01_investigation/next_session_root_cause_report.md`
- `research/test_video_benchmarks/reports/test_01_investigation/next_session_validation_matrix.md`
- `research/test_video_benchmarks/reports/test_01_investigation/next_temporal_root_findings.md`
- `research/test_video_benchmarks/reports/test_01_investigation/player_court_pose_audit.md`
- `research/test_video_benchmarks/reports/test_01_investigation/player_tracking_experiments.md`
- `research/test_video_benchmarks/reports/test_01_investigation/production_architecture_audit.md`
- `research/test_video_benchmarks/reports/test_01_investigation/rally_failure_taxonomy.md`
- `research/test_video_benchmarks/reports/test_01_investigation/rally_segmentation_audit.md`
- `research/test_video_benchmarks/reports/test_01_investigation/regression_report.md`
- `research/test_video_benchmarks/reports/test_01_investigation/remaining_failure_review.md`
- `research/test_video_benchmarks/reports/test_01_investigation/root_cause_analysis.md`
- `research/test_video_benchmarks/reports/test_01_investigation/shuttle_model_comparison.md`
- `research/test_video_benchmarks/reports/test_01_investigation/shuttle_perception_audit.md`
- `research/test_video_benchmarks/reports/test_01_investigation/temporal_alignment_audit.md`
- `research/test_video_benchmarks/reports/test_01_investigation/temporal_alignment_tests.md`
- `research/test_video_benchmarks/reports/test_02/TEST2_COMPONENT_VALIDATION.md`
- `research/test_video_benchmarks/reports/test_02/TEST2_FAILURE_ANALYSIS.md`
- `research/test_video_benchmarks/reports/test_02/TEST2_REPRODUCTION.md`
- `research/test_video_benchmarks/reports/test_03/TEST3_SEQUENTIAL_EVALUATION_REPORT.md`
- `research/test_video_benchmarks/reports/test_04/TEST4_SEQUENTIAL_EVALUATION_REPORT.md`
- `research/test_video_benchmarks/reports/test_06/TEST6_SEQUENTIAL_EVALUATION_REPORT.md`
- `research/test_video_benchmarks/reports/test_07/TEST7_SEQUENTIAL_EVALUATION_REPORT.md`
- `research/test_video_benchmarks/reports/test_09/TEST9_SEQUENTIAL_EVALUATION_REPORT.md`
- `research/test_video_benchmarks/reports/test_10/TEST10_SEQUENTIAL_EVALUATION_REPORT.md`


## 8. Definitive 4 December removal and migration register

All retired tracked bytes remain in `b43e06a`; use `git show b43e06a:<path>`. The 107 Markdown removals listed in §7 plus these 63 additional Markdown removals equal 170. Paths below are repository-relative.

### Additional Markdown retirements (63)

- `research/ANALYTICS_CHECKPOINT_REPORT.md`
- `research/Badminton_Advanced_Techniques_and_Research_Gaps.md`
- `research/Badminton_Analytics_Contribution_Map.md`
- `research/COMPREHENSIVE_EIGHT_VIDEO_GROUND_TRUTH_EVALUATION.md`
- `research/CONSOLIDATED_SEQUENTIAL_BENCHMARK_REPORT.md`
- `research/DOUBLES_VALIDATION_REPORT.md`
- `research/EXTERNAL_BADMINTON_REPOSITORIES_ANALYSIS.md`
- `research/GENERALIZATION_EVALUATION_REPORT.md`
- `research/GPU_PERFORMANCE_REPORT.md`
- `research/PIPELINE_COMPONENT_VALIDATION.md`
- `research/PIPELINE_GENERALIZATION_REPORT.md`
- `research/PIPELINE_PERFORMANCE_REPORT.md`
- `research/PIPELINE_REMAINING_ISSUES.md`
- `research/PIPELINE_REPAIR_IMPLEMENTATION_REPORT.md`
- `research/PRODUCTION_ADDITIONAL_DATA_PROVENANCE.md`
- `research/PRODUCTION_BOUNDARY_REVIEW.md`
- `research/PRODUCTION_CACHE_COMPLETION_PROVENANCE_REPORT.md`
- `research/PRODUCTION_COMPONENT_INVENTORY.md`
- `research/PRODUCTION_CONTACT_ASSOCIATION_REVIEW.md`
- `research/PRODUCTION_CONTACT_SHOT_REPORT.md`
- `research/PRODUCTION_LLM_BUDGET_REPORT.md`
- `research/PRODUCTION_MEDIA_COMPATIBILITY_REPORT.md`
- `research/PRODUCTION_PRODUCT_SMOKE_REPORT.md`
- `research/PRODUCTION_READINESS_ANNOTATION_PROTOCOL.md`
- `research/PRODUCTION_READINESS_EXPERIMENT_RESULTS.md`
- `research/PRODUCTION_READINESS_FINAL_REPORT.md`
- `research/PRODUCTION_READINESS_VALIDATION_MATRIX.md`
- `research/PRODUCTION_RELEASE_INDEPENDENT_REVIEW.md`
- `research/PRODUCTION_SCENE_REPORT.md`
- `research/README-finebadminton-reference.md`
- `research/README-osnet-review.md`
- `research/Real-Time Badminton Analytics Platform — Product Vision, AI Pipeline & System Architecture.md`
- `research/Realtime_Badminton_AI_Research_and_Architecture_Report.md`
- `research/SEQUENTIAL_BENCHMARK_INDEX.md`
- `research/TEST10_SEQUENTIAL_EVALUATION_REPORT.md`
- `research/TEST1_TEST2_COMPARISON.md`
- `research/TEST2_COMPONENT_VALIDATION.md`
- `research/TEST2_EVALUATION_REPORT.md`
- `research/TEST2_FAILURE_ANALYSIS.md`
- `research/TEST2_REPRODUCTION.md`
- `research/TEST3_SEQUENTIAL_EVALUATION_REPORT.md`
- `research/TEST4_SEQUENTIAL_EVALUATION_REPORT.md`
- `research/TEST6_SEQUENTIAL_EVALUATION_REPORT.md`
- `research/TEST7_SEQUENTIAL_EVALUATION_REPORT.md`
- `research/TEST9_SEQUENTIAL_EVALUATION_REPORT.md`
- `research/benchmark_audit.md`
- `research/component_test_report.md`
- `research/experiment_matrix.md`
- `research/final_benchmark_report.md`
- `research/next_contact_scene_report.md`
- `research/next_session_final_report.md`
- `research/next_session_validation_matrix.md`
- `research/next_temporal_root_findings.md`
- `research/participant-annotation-protocol.md`
- `research/regression_report.md`
- `research/shot-annotation-protocol.md`
- `research/shuttle_model_comparison.md`
- `research/temporal_alignment_audit.md`
- `research/test_video_benchmarks/README.md`
- `research/test_video_benchmarks/RETENTION_NOTICE.md`
- `research/test_video_benchmarks/reports/shared_component_and_pipeline/PIPELINE_REMAINING_ISSUES.md`
- `research/test_video_benchmarks/reports/test_02/TEST2_EVALUATION_REPORT.md`
- `research/tracking-annotation-protocol.md`

### Retired Python files (87)

- `research/audit_a_benchmark.py`
- `research/audit_b_temporal.py`
- `research/audit_c_observations.py`
- `research/audit_c_paired_inference.py`
- `research/audit_c_window_contract.py`
- `research/audit_d_player_observations.py`
- `research/audit_e_contacts.py`
- `research/audit_f_fsm_probes.py`
- `research/compare_court_isolation.py`
- `research/evaluate_court_isolation.py`
- `research/evaluation/bst_shadow.py`
- `research/evaluation/bst_shadow_session.py`
- `research/evaluation/compare_motion_draft.py`
- `research/evaluation/inspect_shuttle_motion.py`
- `research/evaluation/run_doubles_probe.py`
- `research/evaluation/task1_team_diagnostic.py`
- `research/finalize_pipeline_investigation.py`
- `research/next_contact_scene_diagnostics.py`
- `research/next_contact_scene_provider_replay.py`
- `research/next_contact_scene_replay.py`
- `research/next_contact_scene_suppression_replay.py`
- `research/next_evidence_hybrid_review.py`
- `research/next_evidence_validate.py`
- `research/next_session_issue_updates.py`
- `research/next_session_results.py`
- `research/next_shuttle_mask_experiment.py`
- `research/next_shuttle_probe.py`
- `research/next_temporal_association.py`
- `research/next_temporal_association_tests.py`
- `research/next_temporal_curve_support.py`
- `research/next_temporal_curve_support_tests.py`
- `research/next_temporal_diagnose.py`
- `research/next_temporal_diagnostic_contract_tests.py`
- `research/next_temporal_merge_model_firsts.py`
- `research/next_temporal_replay.py`
- `research/next_temporal_review_hybrid.py`
- `research/next_temporal_static_cluster.py`
- `research/next_temporal_static_cluster_replay.py`
- `research/next_temporal_static_cluster_tests.py`
- `research/next_temporal_trajectory_probe.py`
- `research/next_temporal_verify_parity.py`
- `research/pipeline_repair_product.py`
- `research/prod_20261105_contact_audit.py`
- `research/prod_20261105_contact_shadow.py`
- `research/production_analytics_checkpoint_probe.py`
- `research/production_association_probe.py`
- `research/production_boundary_fresh_audit.py`
- `research/production_boundary_review.py`
- `research/production_browser_media.py`
- `research/production_component_inventory.py`
- `research/production_external_replay_reference.py`
- `research/production_hls_audio_control.py`
- `research/production_hls_migration.py`
- `research/production_hls_timestamp_probe.py`
- `research/production_llm_budget_feasibility.py`
- `research/production_media_report.py`
- `research/production_product_smoke.py`
- `research/production_result_report.py`
- `research/production_runtime_probe.py`
- `research/production_scene_probe.py`
- `research/production_scene_raw_residual.py`
- `research/production_semantic_candidate.py`
- `research/production_tracker_component_comparison.py`
- `research/reanalyse_isolated.py`
- `research/replay_rally_evidence.py`
- `research/run_evidence_ablations.py`
- `research/run_fsm_ablations.py`
- `research/run_pipeline_experiment.py`
- `research/temporal_gap_probes.py`
- `research/temporal_repair_experiments.py`
- `research/test2_annotation_audit.py`
- `research/test2_component_diagnostics.py`
- `research/test2_timestamp_validation.py`
- `research/tests/test_bst_format_capabilities.py`
- `research/tests/test_bst_shadow.py`
- `research/tests/test_draft_motion_comparison.py`
- `research/tests/test_production_hls_migration.py`
- `research/tests/test_production_product_smoke.py`
- `research/tests/test_production_result_report.py`
- `research/tests/test_production_runtime_probe.py`
- `research/tests/test_production_tracker_component_comparison.py`
- `research/tests/test_shuttle_motion_comparison.py`
- `research/tests/test_test2_annotation_audit.py`
- `research/tests/test_test2_component_diagnostics.py`
- `research/tests/test_test2_timestamp_validation.py`
- `research/validate_phase2_tracknet_runtime.py`
- `research/validate_tracknet_onnx_runtime.py`

### Relocated evaluation-only files (85: 74 Python, 10 JSON, 1 TOML)

| Original | Current |
|---|---|
| `research/PRODUCTION_READINESS_FAILURE_INVENTORY.json` | `evaluation/ground_truth_validation/historical_research_evidence/PRODUCTION_READINESS_FAILURE_INVENTORY.json` |
| `research/benchmark_audit.json` | `evaluation/ground_truth_validation/historical_research_evidence/benchmark_audit.json` |
| `research/benchmark_cached_models.py` | `evaluation/tools/benchmark_cached_models.py` |
| `research/build_failure_cases.py` | `evaluation/tools/build_failure_cases.py` |
| `research/compare_rally_experiments.py` | `evaluation/tools/compare_rally_experiments.py` |
| `research/evaluate_session.py` | `evaluation/tools/evaluate_session.py` |
| `research/evaluation/benchmark_reference_session.py` | `evaluation/tools/benchmark_reference_session.py` |
| `research/evaluation/compare_pipeline_reference.py` | `evaluation/tools/compare_pipeline_reference.py` |
| `research/evaluation/fresh_component_diagnostic.py` | `evaluation/tools/fresh_component_diagnostic.py` |
| `research/evaluation/replay_reference_events.py` | `evaluation/tools/replay_reference_events.py` |
| `research/evaluation/run_clip_probe.py` | `evaluation/tools/run_clip_probe.py` |
| `research/evaluation/run_pipeline_reference.py` | `evaluation/tools/run_pipeline_reference.py` |
| `research/evaluation/sample-rally-draft.json` | `evaluation/ground_truth_validation/historical_research_evidence/sample-rally-draft.json` |
| `research/evaluation/shuttleset_reference.py` | `evaluation/tools/shuttleset_reference.py` |
| `research/evaluation/validate_review_csv.py` | `evaluation/tools/validate_review_csv.py` |
| `research/evidence_registry.json` | `evaluation/ground_truth_validation/historical_research_evidence/evidence_registry.json` |
| `research/experiment_results.json` | `evaluation/ground_truth_validation/historical_research_evidence/experiment_results.json` |
| `research/finebadminton_reference.py` | `evaluation/tools/finebadminton_reference.py` |
| `research/next_evidence_audit_results.json` | `evaluation/ground_truth_validation/historical_research_evidence/next_evidence_audit_results.json` |
| `research/next_evidence_compare_runs.py` | `evaluation/tools/next_evidence_compare_runs.py` |
| `research/next_evidence_provenance.py` | `evaluation/tools/next_evidence_provenance.py` |
| `research/next_session_experiment_results.json` | `evaluation/ground_truth_validation/historical_research_evidence/next_session_experiment_results.json` |
| `research/next_session_failure_inventory.json` | `evaluation/ground_truth_validation/historical_research_evidence/next_session_failure_inventory.json` |
| `research/normal_timestamp_audit.py` | `evaluation/tools/normal_timestamp_audit.py` |
| `research/participant_benchmark.py` | `evaluation/tools/participant_benchmark.py` |
| `research/pipeline_repair_completion.py` | `evaluation/tools/pipeline_repair_completion.py` |
| `research/pipeline_repair_evaluation.py` | `evaluation/tools/pipeline_repair_evaluation.py` |
| `research/pipeline_repair_performance.py` | `evaluation/tools/pipeline_repair_performance.py` |
| `research/pipeline_repair_run_analysis.py` | `evaluation/tools/pipeline_repair_run_analysis.py` |
| `research/production_contact_result_audit.py` | `evaluation/tools/production_contact_result_audit.py` |
| `research/production_dataset_protocol.py` | `evaluation/tools/production_dataset_protocol.py` |
| `research/production_external_reference_report.py` | `evaluation/tools/production_external_reference_report.py` |
| `research/production_external_semantic_replay.py` | `evaluation/tools/production_external_semantic_replay.py` |
| `research/production_external_stress.py` | `evaluation/tools/production_external_stress.py` |
| `research/production_media_probe.py` | `evaluation/tools/production_media_probe.py` |
| `research/production_readiness_dataset_manifest.json` | `evaluation/ground_truth_validation/historical_research_evidence/production_readiness_dataset_manifest.json` |
| `research/production_readiness_exposure_history.json` | `evaluation/ground_truth_validation/historical_research_evidence/production_readiness_exposure_history.json` |
| `research/production_replay_parity_audit.py` | `evaluation/tools/production_replay_parity_audit.py` |
| `research/production_resource_guard.py` | `evaluation/tools/production_resource_guard.py` |
| `research/pyproject.toml` | `evaluation/pyproject.toml` |
| `research/replay_cached_observations.py` | `evaluation/tools/replay_cached_observations.py` |
| `research/scene_epoch_audit_v3.py` | `evaluation/tools/scene_epoch_audit_v3.py` |
| `research/shot_benchmark.py` | `evaluation/tools/shot_benchmark.py` |
| `research/src/bai_research/__init__.py` | `evaluation/src/bai_research/__init__.py` |
| `research/test2_causal_analysis.py` | `evaluation/tools/test2_causal_analysis.py` |
| `research/test2_evaluation.py` | `evaluation/tools/test2_evaluation.py` |
| `research/test2_failure_package.py` | `evaluation/tools/test2_failure_package.py` |
| `research/test2_resource_report.py` | `evaluation/tools/test2_resource_report.py` |
| `research/test2_source_frame_cache.py` | `evaluation/tools/test2_source_frame_cache.py` |
| `research/tests/test_catalog_codec21.py` | `tests/evaluation/test_catalog_codec21.py` |
| `research/tests/test_catalog_codec22.py` | `tests/evaluation/test_catalog_codec22.py` |
| `research/tests/test_external_harness_binding.py` | `tests/evaluation/test_external_harness_binding.py` |
| `research/tests/test_finebadminton_reference.py` | `tests/evaluation/test_finebadminton_reference.py` |
| `research/tests/test_motion_acquisition_audit_v1.py` | `tests/evaluation/test_motion_acquisition_audit_v1.py` |
| `research/tests/test_participant_benchmark.py` | `tests/evaluation/test_participant_benchmark.py` |
| `research/tests/test_pipeline_repair_completion.py` | `tests/evaluation/test_pipeline_repair_completion.py` |
| `research/tests/test_pipeline_repair_performance.py` | `tests/evaluation/test_pipeline_repair_performance.py` |
| `research/tests/test_pipeline_repair_run_analysis.py` | `tests/evaluation/test_pipeline_repair_run_analysis.py` |
| `research/tests/test_production_cache_catalog.py` | `tests/evaluation/test_production_cache_catalog.py` |
| `research/tests/test_production_contact_result_audit.py` | `tests/evaluation/test_production_contact_result_audit.py` |
| `research/tests/test_production_dataset_protocol.py` | `tests/evaluation/test_production_dataset_protocol.py` |
| `research/tests/test_production_external_reference_report.py` | `tests/evaluation/test_production_external_reference_report.py` |
| `research/tests/test_production_external_semantic_replay.py` | `tests/evaluation/test_production_external_semantic_replay.py` |
| `research/tests/test_production_external_stress.py` | `tests/evaluation/test_production_external_stress.py` |
| `research/tests/test_production_replay_parity_audit.py` | `tests/evaluation/test_production_replay_parity_audit.py` |
| `research/tests/test_production_resource_guard.py` | `tests/evaluation/test_production_resource_guard.py` |
| `research/tests/test_reference_session_benchmark.py` | `tests/evaluation/test_reference_session_benchmark.py` |
| `research/tests/test_repair_diagnostic_evidence.py` | `tests/evaluation/test_repair_diagnostic_evidence.py` |
| `research/tests/test_repair_recovery_interfaces.py` | `tests/evaluation/test_repair_recovery_interfaces.py` |
| `research/tests/test_replay_cached_observations.py` | `tests/evaluation/test_replay_cached_observations.py` |
| `research/tests/test_scene_epoch_audit_v3.py` | `tests/evaluation/test_scene_epoch_audit_v3.py` |
| `research/tests/test_scene_epoch_feature_origins_v4.py` | `tests/evaluation/test_scene_epoch_feature_origins_v4.py` |
| `research/tests/test_semantic_source_intervention.py` | `tests/evaluation/test_semantic_source_intervention.py` |
| `research/tests/test_shot_benchmark.py` | `tests/evaluation/test_shot_benchmark.py` |
| `research/tests/test_shuttleset_reference.py` | `tests/evaluation/test_shuttleset_reference.py` |
| `research/tests/test_test2_causal_analysis.py` | `tests/evaluation/test_test2_causal_analysis.py` |
| `research/tests/test_test2_evaluation.py` | `tests/evaluation/test_test2_evaluation.py` |
| `research/tests/test_test2_failure_package.py` | `tests/evaluation/test_test2_failure_package.py` |
| `research/tests/test_test2_resource_report.py` | `tests/evaluation/test_test2_resource_report.py` |
| `research/tests/test_test2_source_frame_cache.py` | `tests/evaluation/test_test2_source_frame_cache.py` |
| `research/tests/test_tracking_benchmark.py` | `tests/evaluation/test_tracking_benchmark.py` |
| `research/tests/test_validate_real_video_runtime.py` | `tests/evaluation/test_validate_real_video_runtime.py` |
| `research/tracking_benchmark.py` | `evaluation/tools/tracking_benchmark.py` |
| `research/validate_real_video_runtime.py` | `evaluation/tools/validate_real_video_runtime.py` |
| `research/validate_redis_runtime.py` | `evaluation/tools/validate_redis_runtime.py` |

Other retired tracked files: `research/next_temporal_replay_template.html`, `research/production_browser_media_entry.tsx`, `research/test_video_benchmarks/.gitignore`. Local link and duplicate-data retirement is documented by the retained collection receipt and local `retired_collection_links.json` in the relocated evidence directory. Original media/session/dataset targets were not deleted.

### Existing current callers/configuration updated in the second pass

- `.gitignore`
- `README.md`
- `docs/multi-court-isolation.md`
- `docs/testing/validate_local.py`
- `engine/tests/test_evaluation_manifest.py`
- `engine/tests/test_media_compatibility.py`
- `engine/tests/test_redis_runtime_harness.py`
- `evaluation/ground_truth_validation/.gitignore`
- `evaluation/ground_truth_validation/README.md`
- `evaluation/ground_truth_validation/orchestration/analyse_native_completed_run.py`
- `evaluation/ground_truth_validation/orchestration/build_test02_matrix.py`
- `evaluation/ground_truth_validation/orchestration/continue_native_test02_postprocessing.py`
- `evaluation/ground_truth_validation/orchestration/evaluate_manifest_components.py`
- `evaluation/ground_truth_validation/orchestration/evaluate_test01_components.py`
- `evaluation/ground_truth_validation/orchestration/evaluate_test02_components.py`
- `evaluation/ground_truth_validation/orchestration/export_completed_analytics.py`
- `evaluation/ground_truth_validation/orchestration/export_native_completed_heatmaps.py`
- `evaluation/ground_truth_validation/orchestration/export_test02_heatmaps.py`
- `evaluation/ground_truth_validation/orchestration/run_controlled_semantic_regression.py`
- `evaluation/ground_truth_validation/orchestration/verify_and_cleanup_test02.py`
- `pyproject.toml`
- `sports/badminton/tests/test_review_csv_validation.py`
- `tests/benchmarking/test_executor_provenance.py`
- `tests/benchmarking/test_experiment_diagnostics.py`
- `tests/benchmarking/test_failure_case_provenance.py`
- `tests/benchmarking/test_run_observation_comparison.py`
- `uv.lock`

New navigation/package marker files: `evaluation/README.md`, `evaluation/tools/__init__.py`, `tests/__init__.py`, `tests/evaluation/__init__.py`. All other relocated executable modules and test sources are listed in the migration table above. No production source under `engine/src`, `sports/badminton/src`, `apps` or `agents` changed during this second pass.
