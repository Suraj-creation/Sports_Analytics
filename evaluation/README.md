# Offline evaluation tooling and evidence

The application does not import this tooling. The live platform lives in
`engine/`, `sports/badminton/`, `agents/`, and `apps/`. This directory houses
the evaluation-only modules, reviewed-label comparison and historical results.
Run from the repository root with `source ../gpu-env.sh` and `.venv/bin/python`;
do not synchronize or replace the configured runtime for a historical run.

## Maintained entry points

| Purpose | Entry point (append `--help` for the exact arguments) |
|---|---|
| Source-bound review CSV, rally, shot, tracking and participant metrics | `python -m evaluation.tools.validate_review_csv`, `evaluation.tools.evaluate_session`, `evaluation.tools.shot_benchmark`, `evaluation.tools.tracking_benchmark`, `evaluation.tools.participant_benchmark` |
| Completed published-clip diagnostic (exact CFR source/proxy verification, immutable event fold, ±1/3/6 frames, class/actor coverage, optional source-bound rally intervals) | `python -m evaluation.tools.published_clip_benchmark` |
| Frozen two-video baseline/final evaluation (B requires source/profile and pre-inference candidate receipt binding) | `python -m evaluation.tools.evaluate_frozen_video` |
| Full-resolution annotated completed pipeline video; exact CFR and packet/source/profile validation, offline folded ledger and observed evidence | `python -m evaluation.tools.render_pipeline_diagnostic` |
| Same-detector shadow tracking (completed fresh ROI-admitted capture, exact baseline reproduction, explicit unknown identity metrics) | `python -m evaluation.tools.compare_tracking_providers` |
| Compare independently frozen runs and failure cases | `python -m evaluation.tools.compare_rally_experiments`, `evaluation.tools.next_evidence_compare_runs`, `evaluation.tools.build_failure_cases` |
| Isolated current-source fresh inference, no annotations consumed by worker | `python -m evaluation.tools.production_external_stress`, `evaluation.tools.validate_real_video_runtime` |
| Native completed-run structural coverage/diagnostics and guard receipts | `evaluation/ground_truth_validation/orchestration/evaluate_manifest_components.py`, `evaluation/ground_truth_validation/orchestration/analyse_native_completed_run.py` |
| Read-only semantic replay and parity | `python -m evaluation.tools.production_external_semantic_replay`, `evaluation.tools.replay_cached_observations` (optional explicit registered contact shadow and declared, non-calibrated image sensitivity) |
| Published-reference import/comparison (diagnostic unless independently reviewed) | `python -m evaluation.tools.finebadminton_reference`, `evaluation.tools.shuttleset_reference`, `evaluation.tools.benchmark_reference_session`, `evaluation.tools.run_pipeline_reference` |
| Dataset provenance, exposure and split eligibility | `python -m evaluation.tools.production_dataset_protocol` |
| Bounded model/component and media/runtime checks | `python -m evaluation.tools.benchmark_cached_models`, `evaluation.tools.fresh_component_diagnostic`, `evaluation.tools.run_clip_probe`, `evaluation.tools.production_media_probe`, `evaluation.tools.validate_redis_runtime` |

Internal helper modules are in `tools/`; the reusable tests are in
`tests/evaluation/` (with some generic engine and benchmark-harness tests in
their existing suites). Run the focused relocation regression with:

```sh
source ../gpu-env.sh
.venv/bin/python -m pytest tests/evaluation tests/benchmarking \
  engine/tests/test_evaluation_manifest.py engine/tests/test_media_compatibility.py \
  engine/tests/test_redis_runtime_harness.py sports/badminton/tests/test_review_csv_validation.py \
  -m 'not gpu and not network and not slow'
```

The evaluation-only workspace package retains its original dependency set;
commands above run from the repo, not the former nonfunctional `bai-bench`
and `bai-eval` package entry points. The production dependency tree is unchanged.

## Frozen evidence vs new execution

- [Canonical evaluation index](ground_truth_validation/reports/CURRENT_VALIDATION_INDEX.md),
  [consolidated results](ground_truth_validation/reports/CONSOLIDATED_EVALUATION_ALL_RESULTS_20261113_v2.md)
  and [first-principles guide](ground_truth_validation/reports/EVALUATION_FROM_FIRST_PRINCIPLES_AND_DIAGNOSIS_SPEC.md)
  contain the preserved evaluation results. The [historical structured evidence](ground_truth_validation/historical_research_evidence/)
  retains byte-identical moved CSV/JSON, original collection manifests and an
  index of retired convenience symlinks with their original targets.
- A new run uses the relocated tools and records the actual new source paths,
  model identities, original annotations, canonical timebase and hashes. Do not
  edit a historical receipt to change an old path or claim a different producer.
- Existing run-specific Test01/Test02/pre-Test03 orchestration, archived
  regression snapshots and historical reports preserve their original source
  layout. They are **historical receipts/scripts**, not the current run entry
  points. Use the exact producer/tool snapshots recorded in each protocol for
  historical replay, including the original `research/` paths. The prior full
  tree is recoverable with `git archive b43e06a` into an *isolated temporary
  directory*; many older runs need a more specific archived revision/source
  snapshot. Some original media were previously retired, so source verification
  remains a prerequisite. Neither migration nor a successful unit test gives
  permission to bypass any historical source/byte binding.
- Generated experiment outputs should be isolated outside the source tree and
  referenced from a versioned results index. Do not create another script/report
  for every probe. Add reusable logic to the relevant existing module and add a
  focused test with explicit evidence status.


## Two-video continuation: independent roles and visual review

The December 4 two-video continuation stores the immutable inputs, source snapshots,
actual fresh GPU worker receipts, and generated outputs under
`artifacts/benchmarking/experiments/two_video_continuation_v1/`. A (120 s
doubles) is the development clip; B (110 s singles) is a distinct match
frozen for this iteration, **historically exposed**, not a never-seen holdout.
Both published references are draft-aligned diagnostic annotations, not
independently reviewed physical ground truth. A's published rally intervals
can support diagnostic IoU scoring; B has shot anchors/outcomes only and
cannot support rally-boundary metrics from partition bounds.

Run each actual inference worker using the archived `run_video.py` (A) or
`run_video_B.py` (B) in that experiment, with the exact source snapshot,
profile and preflight recorded there. The B worker requires an A-only
candidate freeze receipt, an explicit baseline/final arm, and matching source
and profile hashes before it imports neural inference. It records the receipt
hash before inference; no benchmark labels are supplied to the worker.

Evaluate A for development decisions before the candidate freeze. Do not
evaluate either B arm until the candidate is frozen and benchmark inference
is closed. Compare each arm without modifying the run or original labels:

```sh
source ../gpu-env.sh
ART="$PWD/artifacts/benchmarking/experiments/two_video_continuation_v1"
# Use the frozen evaluation manifest's independently saved SHA-256, not a new
# hash calculated after a label edit. This command creates a new directory.
.venv/bin/python -m evaluation.tools.evaluate_frozen_video \
  --run "$ART/A_final" --arm final \
  --evaluation-freeze "$ART/evaluation_only_A/evaluation_manifest.json" \
  --evaluation-freeze-sha256 3f19a36591c194fb62805de4e51adac25f8afbe333f875259d22e3e69bc73bff \
  --output "$ART/A_final_eval_reproduction"

.venv/bin/python -m evaluation.tools.evaluate_frozen_video \
  --run "$ART/B_final" --arm final \
  --evaluation-freeze "$ART/evaluation_only_B/evaluation_manifest.json" \
  --evaluation-freeze-sha256 ec98ec2eb1cfe08602a21af2e4590f631a638027e70eed420cd6d007dc53ad17 \
  --candidate-receipt "$ART/final_candidate_freeze.json" \
  --output "$ART/B_final_eval_reproduction"
```

Use `A_baseline` and `B_baseline` with `--arm baseline` for the unchanged
source arm. Do not change any frozen references or use B results for tuning.
The wrapper verifies the completed worker's source/configuration/reference
binding and delegates all metric arithmetic to the same frozen
`published_clip_benchmark`/shot/rally evaluator modules; new guards do not
rescale denominators or reinterpret published anchors.

Render source-bound diagnostics after measured inference runs, not concurrently
with a timed benchmark:

```sh
CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
MKL_NUM_THREADS=1 .venv/bin/python -m evaluation.tools.render_pipeline_diagnostic \
  --run "$ART/A_final" --video-manifest "$ART/video_A_manifest.json" \
  --output "$ART/visuals_A_final_reproduction"
# Substitute B_final, video_B_manifest.json, and a new B output directory.
```

The renderer consumes immutable completed observations and the final folded
event ledger. It does **not** run inference or add identities, physical
contacts, shots or points. The canonical proxy image region stays
at native resolution with a separate evidence panel and observation overlays. Green boxes
indicate current detector matches, orange boxes carried or unknown
freshness, skeletons current-frame COCO-17 joints, and racket ellipses
observed geometry estimates. Raw shuttle peaks and adjacent unassociated raw
peak links are separate from selected observed associations; missing/replay/
invalid-context segments do not bridge. Point and OCR events remain
distinct; provisional, unresolved and retracted events are labelled,
never silently promoted. The video is an offline final-ledger view, not
a measurement of live publication timing. Output frame count and all rational
PTS are validated against the prepared source input; the historical upstream
raw videos' original PTS were not reconstructed during clip preparation.
`receipt.json` binds the source, profile, packet, event database, annotated
video and event-frame image hashes and verifies no input artifacts changed.
