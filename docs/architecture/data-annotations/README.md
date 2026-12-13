# Badminton Test 1 — annotation and evaluation

Start with these two editable Word documents:

1. [Ground truth dataset guide (.docx)](01_Test1_Ground_Truth_Dataset_Guide.docx) —
   plain-language methodology, dataset inventory, example records, field meanings
   and evidence limitations.
2. [Evaluation matrix and results (.docx)](02_Test1_Evaluation_Matrix_Results.docx) —
   original baseline, Tune Vision Pipeline workflow, frame-level fixes, screenshots,
   final full-video matrix and the player-tracking follow-up.

## Portable data and reports

| File or directory | Purpose |
|---|---|
| [Test 1 ground-truth dataset (ZIP)](test1-ground-truth-20261210.zip) | Reviewed labels, source-frame index and supporting evaluation tables. 34 files, 3.48 MB. [SHA-256](test1-ground-truth-20261210.zip.sha256) |
| [Reviewed reference dataset](../../../evaluation/annotations/reference/test1/) | Exact authored court, rally, contact, shot, shuttle, pose, racket and scoreboard review records; source identity and integrity checks. |
| [Annotation/evaluation scripts](../../../evaluation/annotations/) | Independent annotation, source-aligned materialization, isolated production comparison and tests. |
| [Full paired evaluation (CSV)](measured-matrix-iteration2.csv) | Iteration 2 against the frozen incumbent, with scope per row. |
| [Historical production matrix (CSV)](measured-matrix.csv) | Original production baseline retained unchanged. |
| [Evaluation report (Markdown)](measured-matrix.md) | Illustrated diagnosis, trial decisions, full paired matrix and player-only follow-up. |
| [Exact-frame diagnosis](../vision-pipeline/test1-tuning-iteration-2.md) | Reference audit, implemented changes, remaining problems and local receipts. |
| [Coverage counts](coverage.json) | Full annotation pilot counts, separating proposals and review evidence. |
| [Dataset manifest](dataset-manifest.json) | Exact source fingerprint, source timebase, review status and local run layout. |
| [Validation receipt](validation.json) | Source-bound structural validation; not accuracy certification. |
| [Publication validation](publication-validation.md) | Regression tests, exact replay, source-binding and package checks before merge. |
| [Pilot metrics](pilot-metrics.json) | Independent annotation proposal QA, not production accuracy. |
| [Research](research.md) / [Test 1 run](test1-run.md) | Research decisions and annotation execution record. |
| [Metric protocol](evaluation-matrix.md) / [Production comparison](production-comparison.md) | Evaluation design, actual baseline and interpretation. |

The full source contains 17,268 frames (1920 × 1080, 30 fps). The
annotations were produced independently of the production pipeline, then
the existing pipeline was run separately against the frozen reference on
the CPU-dev profile. Neither the limited reviewed sample nor the dense machine
proposals are a fully adjudicated golden dataset. A result marked unknown,
unavailable or unreviewed is not a confirmed negative.

## Local evidence versus Git

The two Word guides include visual examples and refer to the local run layout:
`artifacts/benchmarking/test1-ground-truth-20261210/` and
`artifacts/benchmarking/test1-production-comparison-20261210T061455Z/`.
The ZIP preserves the folder structure of the annotation run. Its README
identifies the directly reviewed labels, approximate alignments and
machine-generated proposals. Extract it and run `sha256sum -c SHA256SUMS`
inside the dataset folder. Evidence-image paths can be resolved by
regenerating frames from the source listed in the manifest. Full frame
images, raw intermediate model outputs, source video, runtime stores and
historical archives remain in the local evidence folders.

The archived CPU baseline used production revision
`b0446e9bb0607d1c2deb241d4ff7fe2c8b9dc1b9`. The
[iteration 2 comparison](measured-matrix.md) records the separately tested
opt-in profile and its result.
