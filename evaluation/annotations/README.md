# Independent annotation pilot

This directory contains standalone, Test-1-specific evaluation/annotation
scripts. Independent annotation tools do not import the production pipeline;
the separate comparison runner explicitly exercises it. Nothing here changes
`engine/`, the application, production sessions or model storage.
These tools **generate proposals, not gold automatically**. The manually
reviewed files and the external labels are distinct, source-bound layers.

## Run and artifact map

Run root: `artifacts/benchmarking/test1-ground-truth-20261210/` (ignored).
The accompanying [Word guides, measured reports and research](../../docs/architecture/data-annotations/README.md)
are committed, along with the [portable reviewed reference](reference/test1/README.md).
The [Test 1 dataset ZIP](../../docs/architecture/data-annotations/test1-ground-truth-20261210.zip)
contains the reviewed records, exact frame index and supporting evaluation tables.
The original run retains the source images, raw proposals and intermediate
artifacts. Use this map to find the complete set of run files:

| Path relative to run root | Use |
|---|---|
| `deliverable/dataset-manifest.json`, `coverage.json` | Source identity, release status, counts and denominators. |
| `dataset/manifest.json`, `frames.jsonl`, `frames/NNN/frame-NNNNNN.jpg` | Native-resolution review frames, original PTS/timebase, original BGR and JPEG hashes. JPEGs are lossy copies, source MP4 authoritative. |
| `dataset/proposals.jsonl` | Every frame: independent person and bright moving spot candidates, motion. No confirmed player or shuttle identity. |
| `court/court-anchor.json`, `court-anchor-overlay.jpg`, `court-frames.jsonl` | One reviewed source geometry, 10 anchor pixel checks for each frame, abstention on insufficient evidence. |
| `pose/pose-proposals.jsonl`, `pose/manifest.json` | 33 joints, local relative z/presence/visibility, mask RLE, native crop transform, one pose per proposed region. No real 3D pose or identity. RLE starts and lengths in C row-major order of thresholded crop raster. |
| `scoreboard/reviewed-representatives.csv`, `clusters-00.jpg`, `source-score-observations.csv` | Actual source representative scoreboard readings and stable appearance propagation; unknown/transition distinct. |
| `reference/shuttleset/` | Raw original-broadcast human source CSVs, original row numbers, license, revision, homography; no original broadcast download. |
| `alignment/rally-alignment.json`, `strokes-external-alignment-proposals.jsonl`, `external-rejections.json` | Independently matched foot-position patterns + reviewed scoreboard constraints and nonoverlap chronology. Missing/rejected mapping preserved. |
| `review/rally-review-*.jpg`, `verified/rally-review.csv` | Visual review of three source anchors for each 37 candidate rally mappings. Purple hitter, yellow opponent, external foot points projected at scale 1.5. |
| `verified/rally-1-2-contacts.csv`, `rally-1-2.json` | Single visual review of all 13 contact intervals, floor/end outcome and score change in one actual rally. |
| `verified/shuttle-review.csv`, `player-pose-racket-1200.json` | 47 directly reviewed source frames with 44 visible/blurred shuttle centers, 3 ambiguous; one approximate person pose/mask/racket/foot sample. |
| `review/rally-1-2-contacts/`, `review/contact-*.jpg`, `review/rally-1-2-landing.jpg`, `review/pose-manual-*.jpg` | Frame-local native evidence for direct annotations. |
| `deliverable/strokes.csv`, `strokes.jsonl`, `rallies.json`, `frame-evidence.jsonl` | Joined layers with review status; raw external alignments retained, corrected contacts stored as inclusive intervals only where reviewed. |
| `deliverable/movement-proposals.csv` | Within anchor-matched rally only, foot proxy and projected ground point; 7 consecutive frames / 0.2 s displacement, no cross-episode interpolation. Derived speed proxy, not measured speed. |
| `deliverable/contact-review-queue.csv` | Remaining contact checks with source frame neighborhoods and raw class/hitter provenance. |
| `deliverable/pilot-metrics.json`, `deliverable/validation.json`, `provenance/unit-tests.log` | Actual sample QA, structural/source verification, tests. Not production accuracy. |
| `provenance/code-sha256sums.txt`, `model-receipts/`, `reference/research-receipts/` | Pinned code/model/data/dependency receipts. |

## Reproduce from an empty run root

Use a separate evaluation env with Python 3.12, av 19.0.1, opencv 5.0.0,
numpy 2.5.3 (existing common installed media tooling used for this run,
not application code). For pose, use a separate `uv` environment with
`mediapipe==0.10.21`, numpy 1.26.4, opencv-contrib-python 4.11.0.86;
never install on production. Obtain official Lite task fp16/1 from
[Google](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task).
Expected SHA256:
`59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a`.
The run was CPU-only due to NVML mismatch. Use bounded workers.

```bash
SRC=../Sports_Analytics/data/benchmarking/test1/Test1_Full_rev.mp4
RUN=/path/to/new/test1-annotation-run
PY=/path/to/media-environment/bin/python
POSEPY=/path/to/pose-environment/bin/python
MODEL=/path/to/pose_landmarker_lite.task
mkdir -p "$RUN"
"$PY" evaluation/annotations/extract_parallel.py "$SRC" "$RUN/dataset" --workers 8
"$PY" evaluation/annotations/court.py "$RUN/dataset" "$RUN/court" --workers 6
"$POSEPY" evaluation/annotations/pose.py "$RUN/dataset" "$RUN/pose" "$MODEL" --workers 10
"$PY" evaluation/annotations/scoreboard.py "$RUN/dataset" "$RUN/scoreboard"
# Review scoreboard source cluster images; create reviewed-representatives.csv.
"$PY" evaluation/annotations/score_observations.py "$RUN/scoreboard" "$RUN/scoreboard/reviewed-representatives.csv" "$RUN/scoreboard/source-score-observations.csv"
# Copy exact public same-match human CSVs and source receipt from the run's reference.
"$PY" evaluation/annotations/align.py "$RUN/dataset" "$RUN/reference/shuttleset" "$RUN/alignment" --score-observations "$RUN/scoreboard/source-score-observations.csv"
"$PY" evaluation/annotations/review.py "$RUN/dataset" "$RUN/alignment" "$RUN/review"
# Visual review produces verified/ records (do not auto-promote).
"$PY" evaluation/annotations/materialize.py "$RUN"
"$PY" evaluation/annotations/evaluate.py "$RUN"
"$PY" evaluation/annotations/validate.py "$RUN" --full-jpeg-hashes
"$PY" -m unittest discover -s evaluation/annotations -p 'test_*.py' -v
```

For exact reproduction of the supplied Test 1 use the [portable source-bound review records](reference/test1/README.md)
and pinned external reference, not another video's ROI or coordinates.
Every manual label must be re-reviewed on a new source digest. The original
pilot's first sequential extraction and interrupted pose shards are retained
in the sibling `_archive/test1-ground-truth-20261210-cleanup/` directory as
diagnostic evidence; completed manifests and merged files are authoritative.
No artifact is claimed independent double-adjudicated gold. A true golden
release needs review of all eligible frames, negatives and ambiguous cases
by independent annotators; use this pilot as a source-bound bootstrap.

## Current production baseline comparison

The subsequent full Test 1 production run and measured matrix are documented in
[production-comparison.md](../../docs/architecture/data-annotations/production-comparison.md).
This measures the current implementation against the existing frozen independent
pilot without providing annotation inputs to the runner. Use a fresh private run,
copy the required model cache files, preserve the label freeze and verify the
source/proxy timeline. The old GPU runtime is still unavailable; CPU-dev results
are explicitly distinct from deployment's GPU profile.

```bash
# From Data-annotations; no pyproject synchronization of the shared environment.
source ../gpu-env.sh
export PYTHONPATH="$PWD/engine/src:$PWD/sports/badminton/src:$PWD/agents/src:$PWD/apps/api/src:$PWD"
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=12 MKL_NUM_THREADS=12 OPENBLAS_NUM_THREADS=1 HF_HUB_OFFLINE=1
# Freeze reference hashes/protocol into a fresh output directory first;
# see the recorded annotation-freeze.sha256 and metric-protocol.json.
../Sports_Analytics/.venv/bin/python evaluation/annotations/run_production.py \
  --video ../Sports_Analytics/data/benchmarking/test1/Test1_Full_rev.mp4 \
  --models ../Sports_Analytics/models --profile cpu-dev --output "$COMPARISON"
../Sports_Analytics/.venv/bin/python evaluation/annotations/compare_production.py \
  --run "$COMPARISON" --reference "$REFERENCE" --output "$COMPARISON/final-evaluation"
```

The evaluator requires a completed session and exact source/annotation hashes.
The optional `--prefix-snapshot` is a separately labelled read-only diagnostic,
not a full-match benchmark. Never replace unreviewed labels with production
outputs. Detailed reports retain confidence, coverage, false-positive scope,
abstention, per-class metrics, event lineage and unavailable measurements.

## Plain-language Word guides and active-folder cleanup

The local run's `documents/` folder and the repository
[documentation directory](../../docs/architecture/data-annotations/README.md) both hold
`01_Test1_Ground_Truth_Dataset_Guide.docx` and
`02_Test1_Evaluation_Matrix_Results.docx`. The first explains generation,
retained datasets, real sample rows, fields/units and evidence status;
the second explains the measured production comparison and metric definitions.

Superseded trials, interrupted and duplicate worker shards and the reproduced
score CSV were relocated to
`artifacts/benchmarking/_archive/test1-ground-truth-20261210-cleanup/`.
The canonical merged tables, feature array and all review evidence remain in
their existing paths. Exact concatenation/array equivalence was verified before
moving duplicate worker files. Completed logs moved into the run's
`provenance/` folder. Its `cleanup-receipt.json` lists all moves.
The original frozen-reference and final label SHA-256 checks passed afterward.
The archival directory is not additional ground truth. Nothing was permanently
deleted, and the data/measurements were not changed.
