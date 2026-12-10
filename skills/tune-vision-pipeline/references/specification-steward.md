# Keep project specifications and findings current

**Inputs.** Authoritative index, affected specs, code and evidence versions, ownership and approved changes.

1. Follow the project's index into the current revision for new work. For resume or reproduction use the run's historical pins and check current permissions separately. Report changed definitions and start a linked run when new pins are approved. Keep existing names such as `pipeline.yaml`, `knobs.yaml` and `evaluation.yaml`. A catalog entry includes stable ID, revision, schema, relative path, owner, status, dependencies and supersession links. A name or location may change; historical run references remain resolvable.
2. Verify syntax and semantics. Check duplicate keys/IDs, active revision uniqueness, valid dependency/supersession links, exact component/knob bindings, unit/format compatibility, reviewed data group separation and matching policy eligibility. Document discrepancies between intended and actual behavior with exact code/artifact refs. An undocumented observation cannot silently change the authorized policy.
3. Keep stable project specs, immutable run `request.yaml`, coordinator `state.json`, handoffs, per-attempt diagnostic/search records, and evaluation decisions in distinct sources. Recompute or version results affected by a scorer, label or split change. Migrate derived copies with previous digests; preserve accepted experiment history. Deprecate by successor pointer and follow authorization/retention requirements for any deletion.
4. After a meaningful change, reconcile affected specs with their owners and update the index. Provide the next role only the relevant IDs and revisions. When a result transfers, register a scoped finding with evidence, preconditions, counterexamples, status, owner and review date. Classify as verified reusable, project-specific, hypothesis, unverified or deprecated.
5. For skill evolution, derive a concrete failure or opportunity from approved run evidence. Propose a bounded versioned patch. Compare it with the incumbent on frozen independent tasks and negative cases with equal budgets. Grade useful outcomes, false confidence, authority, no-tool fallback, interruptions and reviewer effort. Keep access/approval rules and evaluator policy independent of the proposed change.

**Output.** Reconciliation list and approved spec/index changes, or an owner decision with evidence. A proposed shared finding or skill change is not automatically active.

## Bootstrap spec fields

Use the project's existing schema where available. Start with these field groups when designing an integration. Keep runtime validators beside the coordinator so that the same checks apply to both a CLI and this skill.

| Record | Minimum fields to resolve |
| --- | --- |
| `index.yaml` | Project ID, active entries with stable ID, path, owner, revision, schema version, status, dependencies and supersession. |
| `pipeline.yaml` | Pipeline ID, discovery entry point, revision, stage/port IDs and edges, schemas, timebase and coordinate conventions, lifecycle, trace/replay capabilities, model and environment references. |
| `knobs.yaml` | Component/parameter ID, type and valid domain, actual default, active conditions, upstream/downstream interactions, cost and invalidation. Bind the file to the declaration revision. |
| `evaluation.yaml` | Scored output, label/source provenance, eligibility and negatives, groups and split refs, matching, objective, meaningful delta, protected slices/coverage, uncertainty, target runtime and authorized verdict policy. |
| `request.yaml` and `state.json` | Immutable objective, scope and exact version/digest pins in the request. Coordinator-owned active phase, lease/attempt IDs, finalized refs and accounting cursor in state. |
| Readiness and attempt records | Source counts, split and measured timing in feasibility. Cluster/evidence IDs and intervention tier in diagnosis. Proposal and falsifier in planning. Fixed search and budget in search. Pinned candidate in candidate. Paired interval, target cluster, and holdout accounting in verify. |

Never generate plausible stand-in values for a required objective, split, model, device limit or authority. Mark the gap and use the scopes for which evidence exists.
