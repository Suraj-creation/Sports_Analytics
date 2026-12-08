# Badminton AI

A video-native analytics platform with a reusable engine and replaceable sport
pipeline components. Badminton is the current domain; the architecture supports
singles, doubles and explicit uncertainty, not assumed player or score identity.

## Start here

- [Engineering and evidence contract](AGENTS.md) (also [CODEX.md](CODEX.md) and
  [CLAUDE.md](CLAUDE.md)).
- [Maintained pipeline specification and model/evaluation matrix](research/BADMINTON_ANALYTICS_COMPREHENSIVE_TECHNICAL_AUDIT_AND_MODEL_EVALUATION.md):
  actual component selection, interfaces, dependencies, measured accuracy and
  resources, limitations and acceptance criteria.
- [Research and retained benchmarks](research/README.md),
  [latest evaluation index](evaluation/ground_truth_validation/reports/CURRENT_VALIDATION_INDEX.md), and
  [beginner's evaluation and diagnosis guide](evaluation/ground_truth_validation/reports/EVALUATION_FROM_FIRST_PRINCIPLES_AND_DIAGNOSIS_SPEC.md).
- [Offline evaluation tooling](evaluation/README.md) — maintained evaluator commands and reusable regression tests; `/research` contains only four documents.
- [December research cleanup and pipeline change record](research/RESEARCH_CLEANUP_AND_PIPELINE_IMPROVEMENTS_20261203.md).

## Local development and validation

Use the existing server environment described in `AGENTS.md` (`source
../gpu-env.sh` and `.venv/bin/python`); do not replace the Pascal-compatible
runtime via dependency synchronization. `start-app.sh` serves the built web app
and API with the configured profile. Run tests and experiments against isolated
data directories, preserve accepted evidence and original sessions, and bind
comparisons to exact source, configuration, model and annotation revisions.

The application can produce reviewable observations and analytics candidates;
completed runs and software-contract tests do not certify physical contact,
stroke, named-player or winner accuracy. Current saved throughput and accuracy
limitations are explicit in the maintained audit. Near-real-time production
acceptance requires measured performance and independently reviewed sporting
evidence, not merely working inference or a populated dashboard.
