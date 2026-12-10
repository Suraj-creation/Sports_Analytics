# Project understanding and architecture

**Inputs.** Objective, project instructions, active spec references, current revision/worktree and available baselines.

1. Locate the application's ordinary entry points. Follow one representative sample and one observed failure from acquisition to delivered output. Read active configurations, registrations and actual component instantiation. Map training, offline evaluation, production and application paths where they diverge.
2. For each stage record implementation and artifact versions, inputs/outputs, upstream/downstream dependencies, schema, units/coordinates, source and canonical timeline, supported formats/devices, effective knobs, temporal history/reset, failure/unknown behavior and observed versus unavailable instrumentation. Include services, state stores and UI presentation only where they affect the intended vision outcome.
3. Inventory the golden data, source binding, labels and reviewed intervals, group split and scope, matching/scoring policy, coverage and device measurement. Distinguish historical runs, verified results, tests, architecture intentions and entries inspected only in source. Look for live configuration drift and existing cache invalidation boundaries.
4. Use the existing host extension points. A native component declares its own contract; an adapter can bridge a legacy boundary and declare partial visibility. A plugin can omit or compose stages. Trace actual replacement and output through the normal runner rather than inferring pluggability from registration metadata.

**Output.** A map with exact file/symbol and artifact references, baseline identity, typed boundaries, evidence/permission constraints, contradictions, and the next investigation that would reduce uncertainty. Share meaningful discoveries before final handoff. Stop with an explicit evidence gap if the objective, source, actual path or intended evaluation cannot be resolved.
