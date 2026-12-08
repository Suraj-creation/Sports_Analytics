<p align="center">
  <img src="docs/readme/project-art.webp" alt="Review lamp locating a shuttle impact and opening its replay frames" width="220">
</p>

<h1 align="center">Badminton AI</h1>

<p align="center"><strong>Turn match footage into rally-by-rally evidence a player can review.</strong></p>

A sports analytics platform with badminton as its first domain. The code and product plan separate reusable processing and review infrastructure from badminton-specific court geometry, scoring, shot semantics, and metrics. Performance and coverage depend on camera placement and the available analysis pipeline.

## Product workflow

The [product brief](PRODUCT.md) describes the footage-to-review workflow. The [badminton design spec](Design/Badminton_Analytics_Complete_Product_Design_Spec_v1.md) documents what players should see and what the current prototype needs to validate.

## Implementation

The [analytics API code](apps/api/src/bai_api/product_analytics.py) projects processing results into product-level analytics. The [web app](apps/web) and [API](apps/api) live in the same repository as the domain pipeline.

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

## Author

Project development by [Suraj Kumar](https://github.com/Suraj-creation). The repository documents the origin and evaluation limits of integrated research components.

## License

See the [repository license](LICENSE.txt).

[Previous README at this revision](https://github.com/Suraj-creation/Sports_Analytics/blob/b43e06a06e722a4b4b2b24225d159f07c4caaf15/README.md).
