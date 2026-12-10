# Project understanding and architecture

**Inputs.** Objective, project instructions, active spec references, current revision/worktree and available baselines.

1. Locate the application's ordinary entry points. Follow one representative sample and one observed failure from acquisition to delivered output. Read active configurations, registrations and actual component instantiation. Map training, offline evaluation, production and application paths where they diverge.
2. For each stage record implementation and artifact versions, inputs/outputs, upstream/downstream dependencies, schema, units/coordinates, source and canonical timeline, supported formats/devices, effective knobs, temporal history/reset, failure/unknown behavior and observed versus unavailable instrumentation. Include services, state stores and UI presentation only where they affect the intended vision outcome.
3. Inventory the golden data, source binding, labels and reviewed intervals, group split and scope, matching/scoring policy, coverage and device measurement. Distinguish historical runs, verified results, tests, architecture intentions and entries inspected only in source. Look for live configuration drift and existing cache invalidation boundaries.
4. Use the existing host extension points. A native component declares its own contract; an adapter can bridge a legacy boundary and declare partial visibility. A plugin can omit or compose stages. Trace actual replacement and output through the normal runner rather than inferring pluggability from registration metadata.

**Output.** A map with exact file/symbol and artifact references, baseline identity, typed boundaries, evidence/permission constraints, contradictions, and the next investigation that would reduce uncertainty. Share meaningful discoveries before final handoff. Stop with an explicit evidence gap if the objective, source, actual path or intended evaluation cannot be resolved.

## Stage trace conformance

Name the boundary the diagnosis or search depends on. For each audited stage invocation, require its ID and version, source or canonical span, effective configuration and relevant state IDs, considered input references or an explicit absence reason, emitted output references, and decisions with reasons for drops, suppression, rejection, deferral or abstention. An explicitly empty result is valid. Missing records mean unavailable evidence. Link many-to-many contributors, suppressors and later revisions or retractions where they affect the conclusion. Pin timebase, coordinates and artifact provenance.

Require the project's conformance check to exercise the ordinary adapter path for a retained case, an explicit empty or dropped case, and a deliberately opaque case. Check stable lineage and reasons, source binding, and output equivalence with tracing disabled. An adapter missing input, output, or decision evidence must fail decision-level conformance at the affected stage, even when its run completes. Treat a legitimate empty batch and a missing trace as different fixtures.

An output-only adapter may still support boundary comparisons and diagnostic planning. Search a downstream setting only if its own boundary passes and the cached or frozen inputs can reproduce the incumbent. Without that evidence, record the instrumentation gap or propose a controlled comparison with an authorized runner. [Provenance model](https://www.w3.org/TR/prov-dm/) · [TIDE](https://dbolya.com/tide/paper.pdf)
