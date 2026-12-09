# Project instructions for Claude

Before every task, coding change, investigation, review or handoff, read
`AGENTS.md`, `CODEX.md` and `CLAUDE.md`. Follow the complete platform contract in
`AGENTS.md`; keep all three instruction files consistent.

- Build a reusable analytics platform: the whole pipeline is a configurable
  plugin, and detection, perception, tracking/identity, contacts, classification,
  segmentation, scoring and analytics have replaceable component contracts.
  Extend existing interfaces instead of creating a second monolithic engine.
- Keep the host in `engine/` domain-neutral. Badminton geometry, interpretation,
  rules and analytics belong in its sport plugin. Other sports or analytics
  pipelines must be incorporable without embedding badminton assumptions in the host.
- Declare typed stage inputs/outputs, configuration/version, capabilities,
  provenance, timeline/coordinates, state lifecycle, cache invalidation and
  failure/unknown behavior. Verify actual component and pipeline replacement.
- Design and evaluate every change for singles and four-player doubles. Infer
  unspecified format through evidence with an explicit uncertain state; respect
  user overrides. Do not silently truncate four people to two or equate a track,
  a person, a team and a scoring slot. Expose extra configuration when required.
- Diagnose real missing contacts, poor shot classes and absent point updates.
  Preserve unknowns, while providing reviewable visual evidence and truthful
  observed-versus-accepted scores. Never invent points to force a final score.
- Compare stage and end-to-end accuracy, coverage, confusion, timing and resources
  against source-bound reviewed labels and a preserved baseline. Runtime passes
  are not labelled accuracy; agent/model-produced labels remain diagnostic.
- Study external repositories outside this codebase and verify each code/model/
  data license before reuse, even for noncommercial work. Keep weights, generated
  data and credentials out of Git and retain required attribution.

Author changes in one designated task worktree. Use Windows by default or
the existing GPU task worktree when the owner moves the continuation there.
Use the same branch and verify the full commit and any scoped patch digest.
Run tests, inference and visual diagnostics in the configured GPU environment.
Preserve unrelated checkouts, sessions, model assets, jobs and accepted
evidence. Commit or push only with explicit authorization.

Use Tune Vision Pipeline and the
[vision pipeline spec](docs/architecture/vision-pipeline/README.md) to work
component by component. Document actual contracts and effective settings,
freeze the baseline, diagnose failures on real footage, and record paired
results with source-bound visuals and explicit evidence limits.
