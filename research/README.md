# Research — four documents, no executable code

The research folder is deliberately documentation-only. There are **four files**:

| Document | Authority |
|---|---|
| [Comprehensive technical audit and model evaluation](BADMINTON_ANALYTICS_COMPREHENSIVE_TECHNICAL_AUDIT_AND_MODEL_EVALUATION.md) | Sole maintained component specification: inputs/outputs, model choices, dependencies, quality/resource matrix and current limitations. |
| [Historical evaluation and research evidence](HISTORICAL_EVALUATION_AND_RESEARCH_EVIDENCE.md) | Consolidated distinct older experiments, source/rights records, reviewed-label protocols and evidence limitations. |
| [Cleanup and pipeline change register](RESEARCH_CLEANUP_AND_PIPELINE_IMPROVEMENTS_20261203.md) | Dated source changes, tests, exact retirement and migration inventory. |
| This index | Navigation, ownership, and recovery policy. |

## Evaluation lives outside research

- [Latest evaluation index](../evaluation/ground_truth_validation/reports/CURRENT_VALIDATION_INDEX.md) and [all preserved aggregate results](../evaluation/ground_truth_validation/reports/CONSOLIDATED_EVALUATION_ALL_RESULTS_20261113_v2.md) are the canonical saved evaluations (Tests 1/2/3/4/6/7/9/10, distinct source revisions/reference families).
- [Beginner's evaluation and diagnosis guide](../evaluation/ground_truth_validation/reports/EVALUATION_FROM_FIRST_PRINCIPLES_AND_DIAGNOSIS_SPEC.md) retains all Test10 field examples, matching mathematics, CPU/GPU execution and causal diagnosis.
- [Evaluation tooling](../evaluation/README.md) contains the maintained reusable non-runtime evaluation commands and their regression tests, separate from the application. The historical structured records and collection/link inventories are [retained here](../evaluation/ground_truth_validation/historical_research_evidence/).

The live platform code is in `engine/`, `sports/badminton/`, `apps/` and `agents/` under the [engineering contract](../AGENTS.md). No production module imports `research`. Some test and evaluation code formerly did; those callers now import the relocated evaluation tools. Never treat one-shot experiment scripts as application requirements.

## Recover a frozen historical document or experiment

Git revision `b43e06a06e722a4b4b2b24225d159f07c4caaf15` contains the exact old research files, including retired reports/scripts/tests. View a file without rebuilding the clutter:

```sh
git show b43e06a:research/TEST10_SEQUENTIAL_EVALUATION_REPORT.md
git ls-tree -r --name-only b43e06a research/
```

For a historic executable, retrieve the **matching producer** and tool snapshot into a separate directory, never overwrite current code or rerun a frozen receipt in place. Original source/model/media hashes and output guards are authoritative; archived source paths and historical run-specific orchestration are not silently rebased. Some large historical media were intentionally retired before this cleanup. The retained link inventory records their previous targets; unlinking the convenience view did not delete any underlying artifact or original session.

Future work: update the master matrix and canonical evaluation outputs rather than creating a new specification or standalone script for each experiment. Reusable evaluator interfaces belong in `evaluation/tools/`; tests in `tests/evaluation/`; actual immutable evidence stays with the versioned evaluation run. Keep ephemeral diagnostics out of the active tree.
