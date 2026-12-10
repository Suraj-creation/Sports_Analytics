# Vision Pipeline Engineering Skill Design

Status: independently reviewed on 8 December 2026 for the instruction package. See the [v0.1.1 developer guide](../../../skills/tune-vision-pipeline/README.md) for the published package. The project runtime and deployment remain proposed.

## A. Vision and engineering method

`$tune-vision-pipeline` takes a vision-oriented application outcome and turns it into a reproducible engineering investigation. It discovers how the outcome is produced, establishes the limits of current evidence, tests plausible explanations, and proposes or implements an authorized improvement. Its output is a decision someone else can reconstruct from the same inputs. A disproved proposal, a documented evidence gap, and a verified improvement are all useful outcomes.

The unit of improvement is the application pipeline: acquisition and decoding, preprocessing, detection or segmentation, inference, tracking, geometry, temporal logic, state, domain rules, storage and application delivery. A stage belongs in scope when its behavior affects a measurable vision outcome. The boundary accommodates sports analytics, OCR, pose, event spotting, segmentation, and multi-model processing. It also covers the API or UI when an otherwise correct intermediate result is lost, delayed, or presented with stronger certainty than its evidence supports.

Diagnosis comes before edits or search. Establish the intended output and what counts as eligible evidence. Reproduce a pinned baseline. Localize the first supported discrepancy, preserve counterexamples, and identify competing explanations. Choose the smallest controlled intervention with a disconfirming outcome. Change the configuration, integration, algorithm, model, annotations, or architecture only through an authorized path that distinguishes its impact. Keep improvements in stage metrics, application outputs, and runtime costs visible separately.

Badminton is the first application. It tests temporal and multi-model attribution, including whether the system can say that the hitter is unresolved while the team is supported. The second pilot uses a detector and tracker with reviewed box and identity data to exercise a different scoring unit and component lifecycle.

## B. What the existing work establishes

| Input | Preserve | Extend or correct |
| --- | --- | --- |
| December 4 requirements | Instrumented components, explicit objectives and constraints, deterministic scoring, a protected holdout, separate diagnosis/planning/search responsibilities. | First observable divergence is a localization result. Causal claims require an intervention, comparison or direct gate evidence with a bounded explanation. |
| Implementation proposal | One named skill, role handoffs, versioned project specs, stable trial IDs, charge reservation, replay and explicit inconclusive outcomes. | Add architecture understanding, implementation, independent verification, stewardship and environment capabilities. Keep the coordinator independent of role prompts and external vendor SDKs. |
| December 7 review | Minimum instrumentation, target-cluster check, paired statistics, target-device measurement, role independence, generated knobs, early second pilot. | Allow output-only legacy adapters with capability gates. Check replay and cheap subset fidelity before search. Treat confirmation feedback as access to evidence even when it is only a verdict. |
| December 8 implementation plan | G0–G2 contact diagnosis first, public-anchor limitations, hand-scored fixture, independent plugin replacement, replay/search and confirmation gates. | Use this design for expanded role, state and execution contracts. The implementation plan remains the detailed pilot sequence. |
| Source inspected during the December 8 review | `SportPlugin`/`SportSession`, session-scoped component registration, perception ports, canonical timeline, interval evaluation, source-bound reference benchmark, replay and evidence-bearing events. | The inspection preceded skill packaging. A project tuning coordinator and some internal stage decisions are still needed. The historical replay script builds the badminton semantic engine directly, uses initial calibration and omits historical reviewer corrections. The existing match assistant has a different purpose. |

The December 4 requirements, implementation proposal, and December 7 review were supplied to the authoring review. Their decisions are summarized above. The historical repository links below pin the inspected revision where the files were available there. [Implementation plan](../plans/2026-12-08-vision-pipeline-tuning-skill.md) · [Host boundary](../../../engine/src/bai_engine/sport.py) · [Component registry](../../../engine/src/bai_engine/components.py) · [Historical replay utility](https://github.com/Suraj-creation/Sports_Analytics/blob/84428a3f8829a5479a49ac31de181f4b4eb114be/research/replay_cached_observations.py) · [Match assistant](../../../agents/src/bai_agents/agent.py)

### Pilot evidence and its limits

Recording `0046` matched 20 of 72 published hit anchors for both historical versions at ±0.20 s. The newer version assigned seven correct court sides among those matches. The historical population is emitted machine strokes inside annotated rally windows evaluated against published start-frame anchors. The 52 unmatched anchors remain a mixture of possible causes to investigate. A separate historical replay's 710 `no_player_observation` cases show an attribution evidence gap in other sessions. Treat disclosed recordings as development or regression, and retain distinct policies for published-anchor agreement and independently reviewed physical contact.

Trace the actual path from reviewed anchor through usable observed shuttle support and motion context, pre-suppression proposal, suppression and gate evidence, emission, time match and target-court attribution. In the current implementation, capture the peak group and competing suppressor, the semantic engine's separate streaming same-player rule, the provisional attribution invocation, and delayed publication or retraction. Trace unmatched emissions back to their origin. Include one supported hit, one rejected candidate, one miss with no candidate and one unavailable stage. Preserve singles, four-player doubles, uncertain format, occlusion, cuts/replays and adjacent courts. Person, track episode, team and scoring slot remain distinct. Frame references use canonical CFR plus source mapping. Airborne shuttle evidence stays in the appropriate image or verified 3D coordinate space. The plan's fixture reconciles 6 eligible labels, 4 scored outputs, 2 matches, 2 false positives and 4 misses.

[Historical comparison](https://github.com/Suraj-creation/Sports_Analytics/blob/84428a3f8829a5479a49ac31de181f4b4eb114be/docs/testing/task2/validation-20261028-continuity/README.md) · [Attribution replay](https://github.com/Suraj-creation/Sports_Analytics/blob/84428a3f8829a5479a49ac31de181f4b4eb114be/docs/testing/task2/contact-attribution-replay.md) · [Reference evaluator](https://github.com/Suraj-creation/Sports_Analytics/blob/84428a3f8829a5479a49ac31de181f4b4eb114be/research/evaluation/benchmark_reference_session.py) · [Part2 annotation audit](../../architecture/audits/part2-label-readiness-20261103.md)

## C. Research and design choices

The [research synthesis](../../research/vision-pipeline-engineering-skill-research-20261208.md) compares the seven streams and tool candidates. Host-native orchestration with a small deterministic project coordinator is the initial choice. Prompt-only orchestration is easy to port, but provides weak run accounting and reproducibility on its own. A managed agent API or workflow engine can help if unattended jobs and integration volume later justify the extra service and operational cost. Neither host session recovery nor provider tracing replaces the project's run and attempt ledger.

Component instrumentation follows the native path where possible. A legacy adapter is a bounded bridge with published capabilities. The project derives an intervention boundary from the failure evidence and reads only the artifacts needed for that task. Keep established artifact names, baseline behavior, and compatible readers. Version changes that alter semantics, especially scorer populations, tolerances, labels and identity mappings.

## D. Orchestration, runtime and component contracts

```mermaid
flowchart LR
    U[User objective and authority] --> O[Skill orchestrator]
    I[Project spec index] --> O
    O <--> R[Specialists and handoff records]
    O --> C[Deterministic coordinator]
    C --> P[Registered pipeline provider]
    P --> E[Observations and decision evidence]
    E --> S[Scorer and comparison]
    S --> C
    C --> L[Run ledger and immutable artifacts]
    L --> O
    C --> V[Independent evaluator]
    V --> H[Human release decision]
```

The lead agent owns task scope, task graph, delegation, and decisions about what to investigate. A future project coordinator validates requests and state transitions, reserves resources, calls the normal runner/adapter, publishes artifacts and computes metrics. The evaluator controls access to sealed confirmation data. Humans approve scope changes, evaluation changes, costly or destructive operations, and production promotion where required. Host tools and project profiles enforce capabilities. Requests, handoffs and transcripts can record authority received from the user or host. Recheck current authority on resume and before external or consequential mutations.

| Mode | Starts with | Terminal artifact |
| --- | --- | --- |
| Understand or plan | Project files, requested outcome and authority | Dependency map, evidence inventory, competing approaches, proposed next experiment. Can operate before a coordinator exists. |
| Diagnose | Frozen baseline and readable development evidence (or authorized runner) | `diagnosis.json` plus a decision summary, with caveats for opaque stages. Existing reports support source review even if physical diagnosis is blocked. |
| Tune | Supported intervention, measurable target, authorized knobs, budget and comparable data | `search.yaml`, trial manifests, and `candidate.json` when a feasible candidate exists. |
| Implement or integrate | Approved bounded proposal, exact base and affected files | Patch, config, artifact pins, documented evidence and review status. Runs only within actual authority. |
| Verify | Frozen incumbent, challenger, policy, eligible evidence and target | `verify.json` with accept, reject or inconclusive and a separate human decision. |
| Status or resume | Run ID and persisted records | Read-only summary or resumed work from the last valid transition, after reconciling active attempts. |
| Improve the skill | Repeated, supported workflow failure or changed host capability | Versioned proposed skill change and independent behavior comparison. |

The orchestrator sequences only the necessary work. It parallelizes independent read-only investigations, preassigns exclusive production-file ownership for approved parallel writes, and keeps one integration owner for shared contracts. At each material dependency or blocker it updates the task graph, forwards the relevant evidence, and revises the task when necessary. Synchronous hosts can run roles sequentially using the same envelopes.

### Provider and component contract

Discover an optional tuning capability through the existing plugin/session entry point. A provider declares its stage DAG, supported modes and evaluation adapters. Native components expose typed inputs and outputs, optional evidence and state boundaries through configured dependencies. A vision-oriented pipeline may omit stages or compose its own branches. Geometry, event semantics, scoring and product interpretation remain domain-owned.

| Part | Required description for a declared capability |
| --- | --- |
| Identity and interface | Stage ID, responsibility, implementation/contract version, upstream and downstream dependencies, named ports, schemas, shape/dtype, units, coordinate reference, timestamp and canonical timeline semantics. |
| Execution and state | Backend/device and format support, actual artifact identity, initialization, causal history or lookahead, reset and restore behavior, outage/failure semantics, representative speed and memory reports if measured. |
| Configuration | Effective defaults, ranges, interactions, supported search tier and earliest affected boundary. Generate `knobs.yaml` from typed declarations, or validate a legacy mapping against effective config. |
| Evidence | Decision outcome and reason, artifact references that can be many-to-many, observation origin, available instrumentation, unsupported reasons, and applicable evaluators/slices. Score labels, track IDs and execution trace IDs occupy separate namespaces. |
| Reproduction | Source, calibration/format/state, weights, dependency/runtime versions, effective config, numeric modes, evidence capability, and pinned acceptance evidence. |

Use output-only evidence to identify a discrepancy at a boundary. Claim internal reasons only when the boundary exposes them. A run-scoped trace sink records native decisions without reimplementing the logic. Retain deterministic examples with source frames for review. Sample operational telemetry separately. Compare no-op versus trace path and trace versus lean behavior for decisions, coverage and dropped frames. Typed schemas, cache validity and role permissions are checked by code where they affect trusted outcomes.

Cache observations by input media/proxy, stage configuration, implementation/model/backend, calibration/format, upstream hashes and temporal state. Cache metrics additionally by prediction/observation hash, labels, split, scorer and matching policy. Use a no-change replay to prove state and output parity before varying a downstream knob. For interpreted services, record request/response schemas, service version if available, timeout/rate limits and permitted capture. Missing replay or determinism restricts the eligible conclusions.

### Observation and verification policy

Freeze groups by physical recording or capture session, including re-encodes, cuts and alternate views. Use development for diagnosis and search, validation to select and freeze one challenger, and protected groups to claim an improvement. Define positive eligibility, reviewed negatives, ambiguous/unreviewed windows, abstentions, tolerances, baseline, target-cluster effect, disconfirming evidence and critical slices in advance. Pair incumbent and challenger over the same independent groups. Sparse groups, undefined precision and missing required device data can be inconclusive. An independently observed breach can justify rejection. Treat published summaries that influence new choices as spent for future adaptive confirmation.

For badminton retain the wider shuttle, contact, hitter/team, shot-class, rally, point/score and resource matrix. Distinguish observed scoreboard values, hypotheses, reconstructions and accepted points. The first pilot can name unscored dimensions while collecting their feasibility. A browser or overlay can confirm usability and linked evidence. Reviewed labels and the deterministic evaluator establish measured accuracy.

### Live communication and durable handoff

Each work unit starts with an objective, task revision, spec pointers, authorized tools/resources, output contract, and stop or blocker criteria. A worker sends a meaningful finding, blocker, request or checkpoint as soon as it changes the next action. Use the host's native messaging to send concise artifact pointers when exposed. Preserve the same event in a durable handoff if the project store exists. A synchronous host returns and consumes the same record at task boundaries. No transport implies no claim of real-time delivery.

```text
schema_version, message_id, in_reply_to, run_id, task_id, task_revision, attempt_id
sender, recipient, kind, objective, current_understanding
finding, evidence_refs[{uri, sha256, access_scope}], confidence_basis, uncertainty
blocker_or_request, requested_direction, artifact_refs, recommended_next
```

Kinds include `assigned`, `started`, `finding`, `blocked`, `request`, `checkpoint`, `redirected`, `superseded`, `result` and `acknowledged`. Record root acknowledgment for material requests. Evidence digests bind deposited artifacts. Resolve artifact references through recipient access checks and use opaque IDs for restricted records. Each author atomically publishes a separate message file addressed by storage-generated safe keys. The lead deduplicates by message ID and accepts control only from an authorized identity for the current task revision and attempt or lease. It retains stale and unverifiable messages as history. Workers write task-scoped output. Only the coordinator applies approved state transitions to its view. Host message IDs are routing details. Logical task IDs survive host changes. When a mailbox exists without live messaging, read it on receipt of assignments, before dependent work and at handoff. When neither the mailbox nor a coordinator exists, keep a chronological decision summary for the current session and report durable resume as unavailable. A fresh role reading a saved checkpoint establishes a new attempt.

Example: Diagnosis reports that missing player observations make an attribution threshold irrelevant in a slice. The lead starts a focused detector-cadence/association research task, sends the proposed discriminating observation back to Diagnosis, and records the revised task objective without discarding the original evidence. If the worker session cannot accept a live message, resume from the stored checkpoint and attach the revised envelope.

## E. Specialist contracts

Eight roles are available. Select the smallest team for the task. An independent researcher and a deterministic coordinator often suffice for a short diagnosis. Specialist outputs are reviewable artifacts or declared evidence gaps.

| Role | Read and do | Write and stop |
| --- | --- | --- |
| Project Understanding and Architecture | Resolve current specs and authority. Inspect entry points, registries, model files and application outputs. Trace a sample from source to delivered result and identify opaque boundaries. | Pipeline map, component inventory, verified paths, evidence and contradictions. Hand off when the objective, pipeline and limits are explicit. |
| Diagnosis | Consume source-bound score/trace pairs, reviewed positives and negatives, and contextual examples. Reconcile eligible populations, examine false and fragile true positives, and test competing explanations where authorized. | `diagnosis.json` with counts, first supported divergences, alternative hypotheses, confidence basis, case refs and disconfirming observation. Stop with missing requirements when unsupported. |
| Research and Planning | Read the diagnostic cluster, component contracts, existing findings and primary sources. Compare plausible interventions, fit, rights, costs and falsifiers. | `proposals.json` including expected and disconfirming results, affected boundaries, controls, reviewed slices, risks and sources. Stop on a decision-ready shortlist or unresolved evidence. |
| Solution Search and Optimization | Read approved proposals, knobs, budget and valid replay boundaries. Pin seed, sampler/version/all effective parameters and constraints. Run approved trials through the coordinator. | `search.yaml`, trial refs and feasible `candidate.json` if supported. Stop at budget, declared plateau, or lack of evidence or feasible settings. |
| Implementation | Start from the authorized base and exclusive file scope. Reuse the existing runner and component APIs, isolate candidate side effects, and preserve ordinary behavior and evidence. | Bounded diff, config/artifact pins, evidence and validation status, changed spec IDs and rollback details. Stop on authority or shared-contract conflict. |
| Independent Verification | Consume the exact candidate, protocol and rubric. Assess reproducibility and regressions. If independence would be compromised by the candidate rationale, first review the evidence without it. Sealed labels stay with the evaluator. | `verify.json` from the evaluator and a reviewer recommendation with evidence. A distinct role prompt alone supplies neither isolation nor proof. |
| Specification Steward | Resolve the index, compare current code and approved intent, and stage schema/semantic checks after meaningful changes. Flag contradictions and stale entries. | Proposed spec/index diffs or a reconciliation report. Deprecate historical definitions with pointers, preserve sealed records, and escalate consequential evaluation changes. |
| Tool and Environment | Check host capabilities and authority, installed tools, execution/data access, dependency licenses, target placement and version compatibility. Select the cheapest suitable surface. | Capability and tool choice, fallback or blocker, approved execution identity and artifact paths. Never infer active SSH/GPU access from a binary or username. |

## F. Living specifications and project records

```text
config/vision-tuning/
  index.yaml                       # Canonical project catalog
  badminton/
    pipeline.yaml                  # Pipeline and typed capabilities
    knobs.yaml                     # Generated or verified effective knobs
    evaluation.yaml                # Approved policies, population and gates
docs/architecture/                 # Accepted/superseded decisions with stable IDs
docs/research/                     # Source findings and rationale
<project-controlled run store>/
  <run-id>/request.yaml            # Immutable authorization, objective and pins
  <run-id>/state.json              # Coordinator view of progress and ledger cursor
  <run-id>/handoffs/<task-key>/<attempt-key>/<message-key>.json
  <run-id>/attempts/<attempt-id>/diagnosis.json
  <run-id>/attempts/<attempt-id>/proposals.json
  <run-id>/attempts/<attempt-id>/search.yaml
  <run-id>/attempts/<attempt-id>/candidate.json
  <run-id>/trials/<trial-id>/<attempt-id>/manifest.json
  <run-id>/verify.json             # Permitted verdict summary, bound to one freeze
  <run-id>/decision.md             # Operator report with artifact links
<restricted evaluator store>/       # Sealed cohort and raw confirmation artifacts
```

Keep existing documents in place. The project index points to approved current paths and can reference local decisions and external research. Each entry carries stable ID, kind, current revision, schema version, state (`draft`, `active`, `superseded` or `retired`), accountable role, relative path and referenced IDs. Example IDs are `badminton.primary.pipeline`, `badminton.primary.knobs`, and `badminton.contact.evaluation`. Stable IDs survive moves; run requests pin normalized content digests, explicit revisions and artifact references. Machine schemas use versioned IDs and strict semantic checks on joins, evidence, and authorization. Narrative notes link to these records.

| Artifact | Authority and update rule |
| --- | --- |
| Index and pipeline | Pipeline owner approves behavior and capabilities. Steward reconciles relevant paths, versions and dependencies. |
| Knobs | Component owner maintains declarations. CI or equivalent semantic validator checks emitted values and effective runtime config. |
| Evaluation | Label steward and evaluation owner approve scope, revision, labels, tolerances, split and target gates. Changes create a new comparison baseline as needed. |
| Request and state | Lead pins authorized scope. Coordinator alone records transitions, resource use and recovery. An approved change to pinned inputs starts a linked run. |
| Diagnosis, proposals, search and candidate | Appropriate role deposits one attempt revision with IDs and evidence. Prior versions remain addressable. |
| Verify and decision | Independent evaluator publishes permitted verdict and binding. Release owner records adoption separately from measured outcome. |
| Research findings and architecture decisions | Author records applicability, contradictory evidence, citations and source pins. Steward records succession and validated use. |

On ingest and CI, check schema versions, references and file scope, duplicate IDs, component/knob consistency, dataset group collisions, evaluation permission and policy/split hashes. Changes that redefine meaning need a new explicit revision and migration or compatible reader. Use a decision record for consequential choices. Historic experiment artifacts remain immutable. The steward may flag a duplicate or retire it through a replacement link. Removal, if authorized, requires retention and reference checks.

### Governed learning

At close, extract a small finding with a stable ID, task family and applicability trigger, component/runtime scope, preconditions, attempted change, measured result or null result, counterexamples, reviewed evidence, provenance, rights classification, owner and review date. Classify findings as verified reusable, project-specific, hypothesis, unverified or deprecated. Lookup by component/failure signature and evidence level. A finding can prioritize an experiment. It confers neither authority nor verified transfer.

A proposed version of the skill is a patch with its rationale. Evaluate it against the incumbent on a frozen behavior suite with rotated private cases and pinned host/model/tool policy. Measure factual artifact quality, permission behavior, false confidence, no-tool fallback, recovery, completion under interruption, and reviewer time. Keep the evaluator and acceptance invariants fixed for the comparison. Human approval and versioned promotion protect installed skills. A context log or an uninterrupted evolution agent can propose a change, with independent evaluation and rollback.

## G. Two-machine execution architecture

This design applies when the repository's current local-only/no-test policy is explicitly replaced for the intended operation and the runtime is authorized. Credential material supplied in conversation belongs outside the repository and package. The owner rotates the exposed password and arranges an approved key or secret-management mechanism. A dedicated, least-privilege execution account is preferable to a broad administrator account. The skill accepts a profile reference. The machine or operator config selects a verified SSH alias and key, including a public route only when explicitly authorized. Use strict host-key checking, noninteractive key authentication and forwarding disabled. Resolve the configured alias and its allowed route at authorized preflight. Do not copy the resolved host, login details or identity files into run artifacts.

1. **Resolve local identity.** Record the user-approved checkout, canonical configured remote, coordinated branch, and base commit. `origin` exists here. The remote GPU checkout path, transport status, pinned host key, and execution account are unverified. Keep uncommitted work local until a commit/synchronization is authorized. Refuse to claim remote parity for a local dirty tree.
2. **Single-writer synchronization.** The local developer or approved integration owner commits and pushes the same branch that the compute host fetches. The compute checkout verifies repository identity and cleanliness, verifies the authorized commit is reachable from the fetched ref, then runs the exact full commit in detached mode. No merge, stash, reset, branch-per-trial or independent GPU-side edits. Reject a dirty or mismatched compute checkout for operator reconciliation.
3. **Bind the environment.** Job manifest pins the full commit, skill package digest, schema versions, approved entry point and validated arguments, lockfile or environment digest, driver/backend/device, source/model/calibration manifests and output allowlist. Use fixed submit/status/cancel/collect operations rather than interpolated shell. Start with a local disk ledger for the coordinator; an SSH-mounted shared SQLite WAL is unsuitable. Use durable submission/status where long jobs can outlive a transport session. Credentials, environment secrets and holdout paths stay out of logs.
4. **Run in isolated output storage.** Reserve compute budget and write a stable job ID before submission. Use a separate attempt ID and output directory for a retry. Worker inputs are read-only where feasible. Run model inference, integration tests or profiling only within the authorized profile. A disconnection is unknown worker state until status reconciliation.
5. **Collect and verify.** Check terminal status, authorized file list, size and hashes before publishing local copies. Keep absolute paths, path traversal, symlink escapes and confidential media out of the transfer boundary. Baseline and challenger get separate output directories. Save metrics, stdout/stderr and the manifest with references to source, device and code. Keep sealed evaluation artifacts in their restricted store.
6. **Synchronize the skill release.** Generate both installations from the same reviewed commit and canonical package export under each host's supported discovery root. Compute the digest over the export or a normalized tracked-file manifest so checkout line-ending conversions do not falsely signal drift. Check the staged version and digest before switching an active installation. Keep the prior release for rollback. A compute-only worker can execute a pinned artifact without launching a second supervising agent. Validate equal schema semantics across platforms.

Recovery reconciles attempts against the receipt and immutable result before retrying or settling spend. Distinguish queued, running, cancelled, failed and unknown worker states. A finished file without expected bytes is incomplete. Record enough runtime detail to explain permitted numerical tolerance, including backend placement, batching, drivers, clocks, power mode and seeds. Server performance is a server measurement until the actual deployment target is benchmarked.

[Git fetch](https://git-scm.com/docs/git-fetch) · [Git switch](https://git-scm.com/docs/git-switch) · [OpenSSH client configuration](https://man.openbsd.org/ssh_config) · [SLSA provenance](https://slsa.dev/spec/v1.2/build-provenance)

## H. One installable skill

```text
skills/tune-vision-pipeline/       # Canonical portable package
  SKILL.md                         # Invocation, workflow routing and guardrails
  README.md                        # Developer install and operation guide
  LICENSE.txt                      # Standalone copy of the repository's MIT notice
  agents/openai.yaml               # Optional Codex display metadata
  references/
    orchestration.md               # Handoff, recovery and capability fallback
    architecture-understanding.md # Intake, map and component contract
    diagnosis.md
    research-planning.md
    solution-search.md
    implementation.md
    independent-verification.md
    specification-steward.md
    tools-environments.md          # Discovery, local/GPU execution and parity
  assets/handoff.schema.json       # Version 1 structured message envelope
```

The canonical package path follows the earlier plan. Host discovery uses a compatible installation location and only one discoverable copy per host. Codex and Claude Code have distinct discovery conventions. The references are internal instructions for logical roles, with no additional invocations or nested `SKILL.md` files. The root routes by task and loads only the references required. The official skill-creator initialized the package. Its validator checks package metadata. Project runtime commands, data manifests, secrets, and stage implementations live outside the portable package. Put executable schema enforcement and the run ledger in the project coordinator. The package may document expected contracts and import a compatible schema from an integrated project by declared version.

Initial capabilities are source-based understanding, research/planning and diagnosis from available evidence. Read-only source review can run without a coordinator. A capability probe establishes whether workflow commands, subagent delegation, live messaging or an approved execution profile actually exist. An absent capability lowers the claim or stops the dependent step. The root must never invent command success, mock trials as real trials, or claim an uninstalled package is available.

## I. Ordered delivery and verification

| Phase | Ship or review | Acceptance evidence |
| --- | --- | --- |
| Research/design | This architecture and the linked synthesis, cross-checked against prior requirements | Source links, traceable decisions, scope conflicts, role boundary and ordered exit gates are reviewed before skill or runner implementation. |
| Controlled skill packaging | One root entry point and nine internal routing references | Official structural validation or equivalent permitted source inspection, role links, no machine-specific secrets, clear unimplemented capability states, host discovery and redacted handoff cases. |
| G0–G2 diagnosis | Pinned development inventory, generic contract and badminton diagnostic report | Hand-fixture counts, renderable evidence references, author-independent diagnosis and an early independent plugin/component swap through host. Reviewed doubles support gates cross-format claims. |
| G3 controlled engineering | No-op replay, one-worker search, implementation handoff and recovery | Same-boundary parity, failed and resumed attempts with correct accounting, valid knob effect, no feasible candidate case, output hashes and source-bound evidence. |
| G4 target and confirmation | Authorized two-machine run, independent evaluator and release decision | Revision and package parity, disconnect/reconcile recovery, actual target workload, paired match-level results, privacy and split isolation, reject/inconclusive/stale-approval fixtures. |
| G5 learning | Skill workflow comparison, candidate procedure updates, second real application if available | Same task/compute budget for an operator-authored workflow and agent-assisted variants, reproduced outcome, reasonable cost, visible handoff behavior, retired proposals retained and independent confirmation. |

Validate each role's artifact contract, role selection from a realistic request, revised instructions arriving while a worker is active, stale message ordering, unsupported tools, interruption at submission and artifact publication, host-version mismatch, and protected holdout access. Outcome grading examines the files and decisions actually produced. Browser-assisted review is appropriate when displaying evidence is part of the requested outcome. It requires an authorized, usable run or checked-in fixture and does not replace score validation. The previous plan gives the concrete pilot test files and future test commands.

## J. Decisions to resolve before the dependent phase

| Decision | Owner and blocking effect |
| --- | --- |
| Review scope and implementation boundary | The mission authorizes local skill authoring after research and architecture review. That review identified authorization provenance, truthful resume fallback and portable references as required corrections. Existing repository restrictions still govern project runner implementation, tests, inference, commits and remote access until explicitly changed for the operation. |
| Label and split sufficiency | Label owner confirms reviewed positives, negatives, independent groups, doubles coverage, acceptable source rights and which historical assets may inform development. Blocks the corresponding empirical claims. |
| Objective and gate numbers | Pipeline/evaluation owners select worthwhile effect, precision/coverage floor, protected slices, group uncertainty method and target resource budget from intended workload. Blocks promotion. |
| Versioned installation and runtime | Operator confirms canonical branch, remote checkout root, least-privilege account, host key, key-based access, execution profile, retention and artifact store. Blocks access and remote installation. |
| Evaluation separation | Owner confirms independent evaluator identity, which footage may be viewed and what feedback leaves its store. Blocks sealed verification. |
| Degree of automation | Start with single writer and one worker. Add external orchestration, parallel search or broader learned-memory distribution after measured need and approved resources. |
