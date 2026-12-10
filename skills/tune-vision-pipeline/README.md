# Tune Vision Pipeline

**Version 0.1.2 · Developer guide**

Use `$tune-vision-pipeline` in Codex to investigate why a vision application misses, misattributes, or delays an output, then choose a change that a reviewer can verify. One lead routes the work across eight internal specialist instructions. It can inspect an existing project, compare documented evidence, plan an experiment, and coordinate authorized implementation or execution through the tools that project provides. The same package applies to object tracking, pose, OCR, segmentation, and multi-stage vision applications.

This release ships instructions, selector metadata, and a versioned handoff schema. Automated experiments, durable job recovery, sealed evaluation and promotion depend on services in the consuming project. The Sports Analytics tuning coordinator and badminton instrumentation are planned work.

## Install and verify discovery

Install `skills/tune-vision-pipeline` from Sports Analytics `main`. Copy the entire skill directory so all eight specialists, shared references, and schemas stay together. Installation requires no GPU or project runtime.

### Codex

Ask Codex to use its bundled installer:

> Use `$skill-installer` with the Git method to install `skills/tune-vision-pipeline` from `Suraj-creation/Sports_Analytics` at ref `main` into my Codex user skills directory `~/.agents/skills`.

To install manually, clone the publication branch in a directory where you have write access. Skip the clone if your existing checkout is already on the intended release ref.

```sh
git clone --depth 1 --filter=blob:none --sparse --branch main https://github.com/Suraj-creation/Sports_Analytics.git tune-vision-pipeline-source
cd tune-vision-pipeline-source
git sparse-checkout set skills/tune-vision-pipeline
```

On macOS, Linux, or Git Bash:

```sh
tuning_skills_root="$HOME/.agents/skills"
tuning_skill="$tuning_skills_root/tune-vision-pipeline"
if [ -e "$tuning_skill" ] || [ -L "$tuning_skill" ]; then
  printf '%s\n' "An install already exists at $tuning_skill"
else
  mkdir -p "$tuning_skills_root" &&
    cp -R skills/tune-vision-pipeline "$tuning_skill"
fi
```

On PowerShell:

```powershell
$tuningSkillsRoot = Join-Path $HOME '.agents/skills'
$tuningSkill = Join-Path $tuningSkillsRoot 'tune-vision-pipeline'
if (Test-Path -LiteralPath $tuningSkill) {
    throw "An install already exists at $tuningSkill"
}
if (-not (Test-Path -LiteralPath $tuningSkillsRoot)) {
    New-Item -ItemType Directory -Path $tuningSkillsRoot -ErrorAction Stop | Out-Null
}
Copy-Item -LiteralPath 'skills/tune-vision-pipeline' -Destination $tuningSkill -Recurse -ErrorAction Stop
```

Open the Skills sidebar or type `$tune-vision-pipeline` in the composer. The skill appears as **Tune Vision Pipeline**. If an existing session has stale discovery, restart Codex and check again. For a repository-only install use that project's `.agents/skills/` directory when its policy permits. Use one discoverable copy per host. Before updating an existing copy, save it outside discovery directories, install the new folder, and check the version in its `SKILL.md`. Use the release's Git commit for a reproducible install. [Codex skill discovery](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

### Claude Code

Use the same clone and copy the directory into `~/.claude/skills/` for personal use or `.claude/skills/` for project use. In Claude Code use `/tune-vision-pipeline`. The role instructions use portable Markdown. The available tools, live messaging, and session recovery depend on the host. [Claude Code skill discovery](https://code.claude.com/docs/en/skills#choose-where-skills-load) · [Agent Skills format](https://agentskills.io/specification)

For a first invocation:

> Use `$tune-vision-pipeline` to map how this project produces contact events. Start from existing specifications and evidence. Identify the first boundary we can inspect for missing or mistimed contacts and propose one controlled comparison. Keep the review source-only.

## Specialist responsibilities

The [entry point](SKILL.md) reads the project's instructions and spec index, identifies the objective and authorized scope, and loads only the relevant references. The references are the core sub-skills. Invoke them through the lead.

| Specialist | Main inputs | Outcome |
| --- | --- | --- |
| [Project understanding and architecture](references/architecture-understanding.md) | Project instructions, active specs, runner, component registration, settings and historical evidence | Actual dependency map with source locations, typed stage inputs/outputs, state/reset behavior, evidence gaps and an investigation priority. |
| [Diagnosis](references/diagnosis.md) | Pinned baseline, source-bound development labels, observations and decisions | Reconciled populations, matched and unmatched evidence, first supported divergence, counterexamples, competing hypotheses and a proposed disconfirming observation. |
| [Research and planning](references/research-planning.md) | Diagnosed cluster, constraints, maintained code, primary sources and earlier findings | Ranked proposals with expected and disconfirming outcomes, scope, cost, risks, rights and artifact versions for model or adapter changes. |
| [Solution search](references/solution-search.md) | Authorized proposal, effective knobs, comparable baseline and trial budget | Bounded search design, trial evidence when execution is available, protected metrics and a pinned feasible candidate or a reason none qualified. |
| [Implementation](references/implementation.md) | Approved candidate, exact base revision, dependencies and file ownership | A scoped change through the existing runner and component contracts, with compatibility, evidence, validation status and rollback instructions. |
| [Independent verification](references/independent-verification.md) | Frozen pair, evaluation policy, approved data, target profile and evidence | Independently reproducible comparison and an accept, reject, or inconclusive recommendation. The evaluator issues the measured verdict and a human decides promotion. |
| [Specification steward](references/specification-steward.md) | Spec index, source and experiment revisions, ownership and approved changes | Reconciled current definitions, historical pins and supersession, scoped findings and reviewed proposals to improve the skill. |
| [Tools and environments](references/tools-environments.md) | Available tools, authorized scope, target, permissions and compatible runtime | Tool choice or fallback, reproducible version and source identity, and verifiable results or a documented blocker. |

## How the roles coordinate

```mermaid
flowchart LR
    I[Scope and baseline] --> D[Map and diagnose]
    D --> R[Research the intervention]
    R --> C[Run an authorized search or change]
    C --> V[Verify the frozen candidate]
    V --> H[Record the decision]
    H --> S[Update specifications and findings]
```

The [orchestration reference](references/orchestration.md) defines task IDs, revisions, owners, dependencies and evidence required at handoff. The lead can parallelize independent hypotheses or research and integrates changes to shared interfaces through one owner. When a specialist finds evidence that affects another task, the lead acknowledges it and redirects that task using a new revision. Use live messaging if present, stored handoffs where a durable store exists, and sequential role execution otherwise.

The [handoff schema](assets/handoff.schema.json) defines version 1 of the message envelope. It carries task and attempt IDs, sender and recipient, kind, evidence references and confidence basis, a blocker or requested direction, and the next action. A coordinator validates state transitions and budget where the project provides it. The coordinator checks the trusted sender and current attempt before accepting a control event. It uses safe storage keys and verifies a recipient's access before resolving evidence. The lead can reopen a checkpoint after losing an agent session. Resuming external execution also requires verified worker state.

The project specification index points to the active pipeline and approved versions of `pipeline.yaml`, `knobs.yaml` and `evaluation.yaml`. Each run pins its code, data, configuration, policy and runtime. `request.yaml` records scope, and coordinator-owned `state.json` records progress. A project integration may produce `diagnosis.json`, `proposals.json`, `search.yaml`, `candidate.json`, `verify.json` and `decision.md`. These artifact names are contracts for a consuming project. When a required service is unavailable, the skill delivers the supported findings and names the missing inputs.

## Pilot and trial gates

- [Feasibility](references/pilot-feasibility.md) inventories eligible physical recordings and their split, and uses paired trace/lean timing of the pinned baseline to size the budget. Name the target device for deployment claims and distinguish server-only measurements.
- [Diagnosis](references/diagnosis.md#use-the-funnel-to-choose-the-target) selects the objective from the development funnel. [Stage conformance](references/architecture-understanding.md#stage-trace-conformance) requires considered inputs, outputs and decision reasons at the affected stage. Missing decision traces limit an opaque stage to output-level diagnosis. Only reachable settings enter search. A Tier D handoff carries evidence and requirements for possible retraining.
- [Orchestration](references/orchestration.md) uses fresh, minimal contexts for substantive tuning roles where authorized and available, with one coordinator writing experiment state. [Search](references/solution-search.md#enable-pruning-only-after-checking-fidelity) starts at the latest reachable replay boundary and measures cheap trial fidelity before pruning.
- [Confirmation](references/independent-verification.md) uses paired independent groups, a worthwhile-gain interval, a prespecified target cluster, and a capped, recorded holdout request. An interval overlapping the margin yields inconclusive.

## Badminton pilot and evidence

Start with the existing sport plugin and real contact decisions. Follow one reviewed anchor from shuttle observations and usable motion context through pre-suppression proposal, suppression, body-evidence gate, emission or retraction, matching, and person or team attribution. Walk unmatched outputs backward for duplicates, replay leakage and unsupported events. Keep canonical frames, source mapping, calibration and observation provenance attached. A stage that exposes only outputs can show where they diverge. A controlled intervention or direct gate evidence is needed to explain the mechanism.

The documented published-anchor benchmark has two singles recordings, `0044` (41 anchors) and `0046` (72). Use both for development or regression in this pilot. The documented set has no separate validation recording or fresh confirmation recording. On `0046`, both historical versions matched 20 hits at ±0.20 seconds and the newer version assigned seven correct court sides among those matches. The aggregate report leaves the player-observed count unavailable. The pilot still needs a comparable trace/lean timing pair and a named deployment target. Historic server figures describe prior workloads. Before claiming a new physical-contact improvement, use fresh reviewed groups and preserve separate singles and four-player doubles evidence.

The first planned milestone is an auditable diagnose-only contact report. Its fixture has six eligible labels and four scored outputs, with two matches, two false positives and four misses. A second detector/tracker fixture exercises a different scoring unit and replaces a component through the same host path. Replay equivalence, bounded search and recovery, and independent confirmation follow once their inputs are available. [Historical anchor comparison](https://github.com/Suraj-creation/Sports_Analytics/blob/84428a3f8829a5479a49ac31de181f4b4eb114be/docs/testing/task2/validation-20261028-continuity/README.md#published-per-hit-reference) · [Implementation plan](https://github.com/Suraj-creation/Sports_Analytics/blob/codex/tune-vision-pipeline/docs/superpowers/plans/2026-12-08-vision-pipeline-tuning-skill.md)

## Tools used and optional integrations

| Used to design, build or publish the skill | What it supplied |
| --- | --- |
| Codex `$skill-creator` | The Agent Skills structure, generated Codex selector metadata and static package validation. |
| Host-native subagents and primary-source research | Parallel review of orchestration, vision evidence, reproducibility and tooling. Independent source review informed the design and specialist instructions. |
| Repository search, Git and Python | Inspection of existing project interfaces and evidence, package/reference and JSON Schema checks, and publication of the developer package. |
| Bundled `$skill-installer` | Developer install route from the published GitHub branch. Its Git method uses a sparse checkout. The manual copy uses the same package. |

For project work, prefer available repo tools and a deterministic scorer. TrackEval and TIDE can support tracking and detection diagnostics. FiftyOne can help inspect large labelled sets, Optuna can propose trials when a bounded sweep is insufficient, and MLflow can index completed runs. OpenTelemetry or Nsight can investigate operational and device bottlenecks. Playwright or authorized browser tools can inspect visible output and evidence links. These are optional integrations. The project selects them for the task, pins required versions and checks access and licenses.

An authorized GPU workflow uses a reviewed Git commit, matching skill export, verified host key, and a project-selected runtime profile. Commit synchronization, job status and artifact collection stay within that approved profile. Credentials and identity files belong in host-managed systems. Use a separate evaluator for sealed data and human approval for consequential changes. The [architecture](https://github.com/Suraj-creation/Sports_Analytics/blob/codex/tune-vision-pipeline/docs/superpowers/specs/2026-12-08-vision-pipeline-engineering-skill-design.md) specifies the local/GPU design, and the [research synthesis](https://github.com/Suraj-creation/Sports_Analytics/blob/codex/tune-vision-pipeline/docs/research/vision-pipeline-engineering-skill-research-20261208.md) records evidence and tool trade-offs.

## Release contents

Copy [SKILL.md](SKILL.md), [Codex selector metadata](agents/openai.yaml), the ten Markdown references, the [handoff schema](assets/handoff.schema.json), the [verification schema](assets/verify.schema.json), this guide, and the [MIT license notice](LICENSE.txt). For reproducibility record the package revision and version before opening an experiment. The public design and research documents provide background. Essential guidance travels with the installed folder.
