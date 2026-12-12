# Badminton Test 1 — annotation and evaluation

Start with these two editable Word documents:

1. [Ground truth dataset guide (.docx)](01_Test1_Ground_Truth_Dataset_Guide.docx) —
   plain-language methodology, dataset inventory, example records, field meanings
   and evidence limitations.
2. [Evaluation matrix and results (.docx)](02_Test1_Evaluation_Matrix_Results.docx) —
   metric definitions, measured production results and the current failure modes.

## Portable data and reports

| File or directory | Purpose |
|---|---|
| [Reviewed reference dataset](../../../evaluation/annotations/reference/test1/) | Exact authored court, rally, contact, shot, shuttle, pose, racket and scoreboard review records; source identity and integrity checks. |
| [Annotation/evaluation scripts](../../../evaluation/annotations/) | Independent annotation, source-aligned materialization, isolated production comparison and tests. |
| [Full paired evaluation (CSV)](measured-matrix-iteration2.csv) | Iteration 2 against the frozen incumbent, with scope per row. |
| [Historical production matrix (CSV)](measured-matrix.csv) | Original production baseline retained unchanged. |
| [Measured evaluation matrix (Markdown)](measured-matrix.md) | Current measured iteration 2 and historical baseline, with interpretation. |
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
Git includes only the compact authored review dataset, scripts, documentation,
and portable report summaries. The paths in the manifest and the guide are
relative to the original private run, not to this documentation directory.
The complete generated frames, raw model predictions, source MP4, runtime
stores, and historical archives are preserved locally, not uploaded to Git.
The measured CPU comparison was performed on production revision
`b0446e9bb0607d1c2deb241d4ff7fe2c8b9dc1b9`, before this documentation and
evaluation-only change.
