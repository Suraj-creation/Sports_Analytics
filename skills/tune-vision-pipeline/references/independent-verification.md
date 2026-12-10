# Verify a frozen candidate

**Inputs.** Exact incumbent and candidate, pinned policy and runner, approved evaluation data, device profile and project evidence.

## Freeze the question and evaluate the pair

1. Pin the challenger selected on validation, the incumbent, scorer, exact operating point, cohort, eligibility and matching rules, target workload, practical improvement margin and protected gates. Freeze the targeted cluster definition and disconfirming outcome using criteria that do not depend on which outputs the candidate emits. Use the same eligible source groups for both systems. Keep the scorer and sealed labels under an independent identity.
2. Compute the primary delta so positive means improvement. Predeclare a paired cluster bootstrap over independent recordings or physical capture groups when the design supports it. Resample the same group IDs for both systems and recompute the declared aggregate metric and delta in each replicate, including the specified weighting or pooling. Do not resample individual frames or events as though independent. Pin the interval method, confidence level, replicate count, seed and minimum support before scoring. With too few independent groups, boundary estimates, unstable resamples or absent denominators, report insufficient evidence or use a predeclared method justified for that design.
3. Score the target cluster separately, including denominators, missed or abstained cases and the disconfirming check. Score held-good slices and whole-stream false outputs. Measure performance on the actual target when required. Treat local replay as evidence for replay parity and record server-only timing separately.

| Verdict | Rule |
| --- | --- |
| `accepted` | A supported lower confidence bound clears the minimum worthwhile gain. The targeted cluster and every required quality, coverage and resource gate pass. |
| `rejected` | A required hard gate clearly fails, or the supported upper confidence bound is below the minimum gain. |
| `inconclusive` | The interval overlaps or touches the margin, a required denominator or capability is missing, or the available independent groups cannot support the reported bound. |

Apply rules to unrounded values. Report acceptance as an evaluation decision. Approval and rollout remain separate records. [Cluster bootstrap](https://bemlar.ism.ac.jp/zhuang/Refs/Refs/field2007jrssb.pdf) · [Few-cluster inference](https://escholarship.org/uc/item/1jq5d0pq)

## Meter and log holdout access

Use one sealed evaluation of a frozen pair per fresh cohort by default. Before access, the evaluator records the cohort/policy and request hashes, authorized requester, query cap and consumed count. Keep a protected log of requests, completion, release of feedback and remaining budget. Reuse an immutable result for an identical authorized request and reconcile interrupted requests before retrying. Register a new query when a different evaluation would access the same cohort, including partial failures after data access. A new run or policy version does not reset access accounting for the same data. Stop at the cap. Any feedback used to select or tune another candidate consumes that cohort for fresh confirmation. Collect new groups for the next confirmatory claim. [Model selection bias](https://www.jmlr.org/papers/v11/cawley10a.html) · [Adaptive holdout reuse](https://arxiv.org/abs/1506.02629)

**Output.** Write project-generated `verify.json` when the evaluator is available. Use the [verification schema](../assets/verify.schema.json) or an equivalent project contract. The schema checks shape and consistency of reported gate statuses. The evaluator verifies the underlying evidence, CI ordering and margin comparison, required gate coverage, and holdout accounting. Record why an unavailable interval is absent. Release only authorized summaries. Keep source-only or historical reviews within their supported claim scope.
