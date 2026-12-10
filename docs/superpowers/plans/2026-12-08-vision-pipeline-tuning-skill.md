# Reusable Vision Pipeline Tuning Skill Implementation Plan

> **Execution boundary.** This document plans future implementation and verification. The current checkout is under the UI-only, no-test workflow in [AGENTS.md](../../../AGENTS.md). Pipeline work and its verification require separate authorization. The fixtures, commands, and run gates below describe future acceptance evidence.

**Goal.** Given a pinned pipeline, a reviewed failure population, and a run budget, produce a diagnosis an engineer can reproduce and, when the evidence supports it, a measured candidate and an independently verified decision.

**Architecture.** Reuse the existing sport-plugin and component entry points. A deterministic coordinator owns evaluation, trial state, budgets, and verdicts. Each domain supplies its own stage description, scoring policy, and trace semantics. The `tune-vision-pipeline` skill guides the operator and consumes typed artifacts from the coordinator.

**Tech stack.** Existing Python workspace, Pydantic for data validation, JSON/JSONL artifacts, pytest fixtures, and the existing sport runner. Use one worker and a seeded sweep first. Consider an optimizer dependency after measuring the limits of that sweep.

**Inputs.** December 4 requirements, the implementation proposal, and the December 7 review PDF are design inputs. See the [historical continuity comparison](https://github.com/Suraj-creation/Sports_Analytics/blob/84428a3f8829a5479a49ac31de181f4b4eb114be/docs/testing/task2/validation-20261028-continuity/README.md), [contact-attribution replay](https://github.com/Suraj-creation/Sports_Analytics/blob/84428a3f8829a5479a49ac31de181f4b4eb114be/docs/testing/task2/contact-attribution-replay.md), [published reference protocol](https://github.com/Suraj-creation/Sports_Analytics/blob/84428a3f8829a5479a49ac31de181f4b4eb114be/research/README-finebadminton-reference.md), and [annotation readiness audit](../../architecture/audits/part2-label-readiness-20261103.md).

## Build the diagnosis path first

The [installable skill](../../../skills/tune-vision-pipeline/README.md) already provides the operator instructions. The first project runtime milestone is **diagnose-only**. An engineer gives it named development footage and a pinned baseline. The tool returns a contact funnel, a matched-event table, reviewable examples, and the cheapest experiment that would distinguish the leading explanations. A precise evidence gap is a valid deliverable. A successful fixture shows that the tool measures what it says. A real-footage diagnosis requires relevant reviewed evidence, and a release improvement requires independent confirmation.

The pilot starts from the historical finding that both versions on recording `0046` matched 20 of 72 published hit anchors at ±0.20 s. The new version resolved seven correct court sides among those matches. The historical scorer evaluated emitted machine strokes inside annotated rallies against published start-frame anchors. The historical evidence cannot assign all 52 misses to detection, and the tolerance measures agreement with the published anchors. Use `0044` and the disclosed `0046` result for development and regression. Keep the two result populations explicit if the pilot also obtains reviewed physical-contact labels or scores standalone contact events.

### Build order and exit gates

| Gate | Build | Required evidence |
| --- | --- | --- |
| G0 | Inventory, label protocol, and pinned baseline | One source-bound baseline and development manifest are identified. Review coverage, format, duplicates, and known gaps are explicit. |
| G1 | Generic contract, trace sink, and diagnosis artifact writer | The same host path diagnoses the badminton fixture and an independent detector/tracker fixture. Component replacement changes the expected output and cache identity. |
| G2 | Badminton contact funnel and report | Exact fixture counts reconcile. Authorized real-footage reports show usable evidence for an emitted hit, a rejected candidate, and a miss without a candidate. |
| G3 | Replay and bounded fixed-weight search | A no-change replay matches the ordinary path at the declared boundary. A complete trial survives interruption with one committed result and one recorded charge for that attempt. |
| G4 | Isolated confirmation and human decision | The sealed evaluator checks one frozen candidate against the incumbent, protects critical slices and the target-device limits, and returns an auditable verdict. |
| G5 | Reusable skill and agent evaluation | A fresh operator can diagnose and resume from the package instructions. Agent assistance earns its cost on the same tasks and budget as the deterministic workflow. |

G0–G2 are the first milestone. G3 needs a measurable failure with a credible control knob and a known replay or fresh-run boundary. G4 needs eligible fresh groups and an authorized target environment. G5 connects the validated project behavior to the published skill once the artifact contracts are stable.

## Proposed file ownership

These paths give the initial implementation a home. Existing interfaces and current uncommitted work take precedence when an executor integrates the plan.

| Area | Files | Responsibility |
| --- | --- | --- |
| Plugin entry point | `engine/src/bai_engine/sport.py`, `engine/src/bai_engine/components.py` | Discover an optional tuning provider through the selected plugin. Extend component metadata only where implemented, including format/device support and replay requirements. |
| Generic tuning | `engine/src/bai_engine/tuning/contracts.py`, `trace.py`, `report.py`, `cli.py` | Typed request and trace contracts, validation, deterministic joins and reporting, thin command entry point. Keep domain labels and thresholds out of these modules. |
| Badminton pilot | `sports/badminton/src/bai_badminton/tuning.py`, `plugin.py`, `perception/pipeline.py`, `events/contact.py`, `engine.py`, `participant_contact.py` | Plugin registration, source-bound contact policy, and trace at existing decisions. Preserve normal event and cache behavior. |
| Read-only reference tools | `research/evaluation/benchmark_reference_session.py`, `research/replay_cached_observations.py` | Reuse source checks, matching and replay semantics where equivalent. Keep the historical benchmark callable with its existing definition. |
| Run control and verification | `engine/src/bai_engine/tuning/store.py`, `search.py`, `verify.py` | Add only at G3/G4. Store trials and budget transitions, evaluate approved configurations, and consume the independent verdict. |
| Skill and project specs | `skills/tune-vision-pipeline/SKILL.md`, `skills/tune-vision-pipeline/references/`, `config/vision-tuning/badminton/` | Instructions and handoff examples, sample `pipeline.yaml` and `evaluation.yaml`, and a generated knob manifest. Keep private manifests and run output in project-controlled storage outside Git. |
| Verification | `engine/tests/test_vision_tuning_contract.py`, `engine/tests/test_independent_pipeline_plugin.py`, `engine/tests/test_vision_tuning_recovery.py`, `sports/badminton/tests/test_contact_diagnosis.py` | Contract, independent runner, source binding, deterministic funnel, singles/doubles protection, and failure recovery. Add fixtures at the phase that uses them. |

## Task 0 — Establish which conclusions the pilot can support

- [ ] **Inventory evidence without processing footage.** Record recording and physical-match IDs, intended capture domain, format and source of that decision, available media/proxy hashes and canonical timeline, known historical baselines and artifact hashes, labels and reviewer provenance, reviewed intervals, and known usage rights. Keep related clips, replays, cropped angles, and re-encodes in one group. Existing rally CSVs do not count as exhaustive contact or four-player identity annotations without review.
- [ ] **Define two scoring policies.** `published_anchor_agreement` preserves the historical eligible windows, event population, and ±0.20 s tolerance. `reviewed_contact` uses independently reviewed source-bound contact frames or intervals, verified negative spans, and a tolerance derived from the review protocol. Pin one policy per comparison. Store ambiguities in contact timing and contact existence separately from hitter/team uncertainty. Have a reviewer annotate eligible windows independently of the pipeline’s predictions, then adjudicate discrepancies.
- [ ] **Pin the baseline and write the data sufficiency record.** Include pipeline revision and dirty source identity if applicable, profile, actual models, calibration, format/roster, tool versions, labels and split fingerprints. Record counts by independent match, format, and important slice. If the available data supports only a singles or anchor-agreement diagnosis, record that claim scope. Obtain eligible reviewed doubles footage before claiming real-footage coverage for both formats.
- [ ] **Record unresolved evaluation inputs.** The pipeline owner sets the production estimand, worthwhile gain, and protected limits after the label inventory. The label owner signs off on source binding, reviewed negatives and groups. The runtime owner names the deployment device and workload. Missing values allow data inventory and diagnostic replay and make confirmation inconclusive. Derive sample adequacy from group variation, desired effect, and slice coverage before confirmation.

**Exit evidence.** An inventory and frozen policy exist for at least one usable development baseline. Independent reviewed data may still be insufficient for a release claim. Confirmed doubles with two visible players remains doubles. Unspecified format can stay uncertain.

## Task 1 — Implement the generic diagnosis contracts

- [ ] **Discover the provider through the existing host.** Add a runtime-checkable optional capability. A selected `SportPlugin` can expose a schema-versioned stage graph and a run-scoped way to attach an optional decision sink via its session creation path. Existing plugins still use the current path when tuning is disabled. Route fixture and ordinary diagnosis through the same session lifecycle. The runner never imports the badminton package directly.
- [ ] **Define the minimum request and trace schemas.** Reject unresolved namespaces, inconsistent hashes, wrong frame origins, incompatible format, and undocumented trace schemas before a run records measurements. A stage declaring decision-level evidence must link every inspected decision to a source span, even when it produces zero candidates. An opaque adapter can declare output-only scope. An absent signal is represented as unavailable.

```text
PipelineSpec = pipeline_id, revision, stages[], supported_modes, scorer_id
StageSpec    = stage_id, parents[], implementation, revision, input/output schema,
               timeline, coordinates, formats, devices, trace_level, replay_support
RunRequest   = mode, pipeline/spec hash, baseline hash, development-manifest hash,
               policy hash, runtime profile, optional requested slices, budget
Decision     = run_id, invocation_id, stage_id, record_id, recording_id,
               canonical frame/span, state/scene identity, artifact IDs,
               contributing input IDs, outcome, reason, optional score and knob
MatchRow     = recording_id, label_id or prediction_id, matched pair if any,
               eligibility, per-stage observations, first supported loss,
               competing explanations, unresolved evidence
```

Use integer canonical frames and the source timestamp mapping supplied by the timeline. Record coordinate reference and calibration version with coordinates. Keep candidate, track episode, reviewed label, participant, team and scoring-slot identities separate. Contributing inputs may span multiple frames or branches. Put evidence references in artifacts and keep high-cardinality identifiers out of metric labels.

- [ ] **Build the deterministic evidence path.** Validate and join the prediction, review and stage trace artifacts. Reuse existing one-to-one matching when it implements the selected policy. Bind labels to source identity before scoring. Compute matches before attribution so the report can follow both labelled misses and unmatched emissions. Use stable ordering and scorer-defined tie-breaking. Record stage states such as `reached`, `rejected`, `abstained`, `unavailable`, and `not_applicable`. Store one report file plus the match table, trace and provenance manifest in a separate run directory.
- [ ] **Exercise the second pipeline before expanding the pilot.** Extend the existing independent-plugin harness to support a small detector/tracker example with independently constructed box labels and a dropped association. Provide its own box matching policy and use the same diagnostics entry point as badminton. Replace its association component and assert that the changed output reaches the report, the affected cache key changes, and the next run rejects stale artifacts from the prior boundary. The test should run with badminton imports blocked.

**Exit evidence.** The test suite verifies plugin selection by configuration, component replacement through a real host call, schema rejection, and a readable diagnosis even when a legacy stage is opaque. The same input evidence and policy produce the same decision rows and counts across executions. Runtime metadata such as wall time is compared separately.

## Task 2 — Instrument the badminton contact funnel

- [ ] **Trace the actual contact decisions.** Capture shuttle acquisition status and trajectory provenance at the perception boundary. Capture missing usable motion context, replay exclusion, pre-suppression candidate, peak suppression with suppressor ID, and candidate acceptance. At the semantic boundary capture body/racket evidence, target-court context, low-support diagnostic turns, accepted contact or emitted stroke, and attributions that remain unknown. Instrument existing decision branches without recalculating the result in a second pipeline. A no-op sink is the default.
- [ ] **Connect the funnel to the scorer’s event population.** For every eligible label, follow usable shuttle context → contact proposal → retained candidate → contact/stroke output → time match → target-court participant evidence → resolved side/person/team. The source policy chooses the emitted event used for final matching. For each miss, report the first supported terminal loss or mark the cause unavailable. A candidate retained at one stage may still be recovered, rejected, or late at a later stage. Audit unmatched output separately for duplicates, replay leakage, and unsupported turns.
- [ ] **Preserve geometry and format decisions.** Carry match format, its evidence or override, scene/calibration reference, and temporal resets into trace and run identity. A floor homography can supply floor/court context. Use image-space shuttle evidence for airborne observations. In doubles, consider all four participants and preserve a resolved team with an unresolved hitter when the evidence supports only the team. Withhold attribution across unresolved court or identity changes.
- [ ] **Publish the operator report.** Give numerator/denominator and coverage at each stage, show which stage has inadequate instrumentation, and rank supported failure clusters by prevalence and relevance. Link canonical frames and reason codes for misses, false outputs, ordinary passes, and near-threshold passes. Keep clips or crops optional and subject to project access. A hypothesis contains the cluster, evidence references, the exact proposed intervention, expected and disconfirming observations, and regressions to check.

### Hand-checkable fixture

Use synthetic trace and prediction artifacts at 25 fps, match within two frames, and place events inside explicitly reviewed windows. The test intentionally uses a different policy from the historical published-anchor report.

| Reviewed label or window | Evidence supplied | Expected scorer/report result |
| --- | --- | --- |
| 100 | Emit at 100 with correct, supported hitter. Emit again at 101. | One match and one duplicate false positive. |
| 200 | A pre-suppression candidate at 200 is dropped and links to its suppressor. Neither produces a scored output. | Miss localized to peak suppression for the candidate at 200. |
| 300 | Only interpolated shuttle support inside an otherwise recorded motion window. | Miss localized to insufficient observed shuttle support. |
| 400 | Emit at 401. A team is supported, and two plausible teammates remain. | Time match and correct team on a team-labelled case. Hitter remains unresolved. |
| 500 | Candidate survives peak selection, fails body-evidence gate, and is persisted as a diagnostic turn. | Miss localized to body-evidence gate. Diagnostic turn is excluded from the selected event population. |
| 600 | Legacy trace unavailable, with no scored output. | Miss with unsupported cause. |
| Reviewed negative at 700 | An emitted event leaks through from a replay. | One false positive, tagged replay. |
| Unreviewed at 900 | Emit at 900. | Excluded from scoring with an explicit unreviewed count. |

Assert six eligible anchors, four eligible scored predictions, two matches, two false positives, four misses, precision 0.50 and recall 2/6. The four missed labels partition as one suppression, one observed-shuttle failure, one body-evidence failure and one unresolved cause. Repeat the fixture with reordered inputs and a stable tie case. Add singles and confirmed doubles fixtures, including two visible of four, an adjacent court, and an identity-breaking cut. Compare ordinary and trace-mode event outputs on the same deterministic fixture so a trace hook cannot silently change the baseline.

**Exit evidence.** Under later authorization, use a development singles match and reviewed doubles match where available. A reviewer can reproduce the funnel counts, inspect an emitted hit, a rejected candidate, and a no-candidate miss at the same frames, and distinguish observed failures from hypotheses. Reconcile all eligible labels and scored outputs. If any necessary source artifact or label population is absent, publish the supported scopes and the exact gap. Select the first tuning target only after this review.

### Proposed diagnose-only entry point

```powershell
python -m bai_engine.tuning.cli diagnose --request .\pilot\request.yaml --run-dir .\runs\contact-diagnosis
python -m bai_engine.tuning.cli status --run-dir .\runs\contact-diagnosis
```

`diagnose` validates a pinned request and writes `manifest.json`, `matches.jsonl`, `trace.jsonl` when supplied by the provider, `diagnosis.json`, and a human-readable `decision.md`. Use `diagnosed` for a supported investigation result and `insufficient_evidence` when the conclusion depends on missing inputs. An invalid request or failed execution gets a separate error status. `status` reads the run record and reports completed steps and unresolved inputs.

## Task 3 — Add verified replay and a bounded search

- [ ] **Make replay boundary and cache identity explicit.** Use the existing cached-observation reader as a reference and route replay through the normal semantic path. Declare which stages require lookback, ordering, state restoration and resets. Compare unchanged replay and ordinary execution on ordered outputs, evidence and frame coverage at the same boundary. A pre-threshold knob needs observations from before that decision. Use fresh execution when evidence, ordering or state parity fails.
- [ ] **Separate observation artifacts from scoring artifacts.** Observation keys bind media/proxy, boundary implementation, runtime/model/config, calibration, format/roster, initial state/history, and upstream artifacts. Scoring keys additionally bind observation/prediction hashes, label and split versions, scorer and policy. Test that a label revision invalidates metrics while reusing unchanged observations, and that a calibration or format change invalidates dependent artifacts and resets incompatible temporal state.
- [ ] **Expose only supported controls.** Derive a typed knob manifest with owner, active condition, legal values, cost and earliest affected stage. A concrete first search is a bounded grid over contact confidence and peak-separation windows **if** adequate reviewed shuttle context reached that decision and unsuppressed candidates are available. With a fixed body-evidence gate, verify that gains survive actual emitted-event scoring. Record an upstream code, data, or retraining recommendation when the dominant failure cannot be affected by authorized parameters.
- [ ] **Use a one-worker trial ledger.** Separate logical trial ID from attempt ID. Reserve budget before each dispatch and persist accounting independently of in-memory progress. Publish immutable result artifacts by ID and hash using an atomic same-volume rename or transaction. Reconcile a completed result before redispatch on resume. Account for actual failed attempts and reconcile unknown worker state before retrying. Reserve capacity for the baseline and final paired replay.
- [ ] **Compare simple search with the incumbent at the same budget.** Start with seeded random or a small grid. Reject invalid settings before evaluation. Emit feasibility, quality and cost separately, including the case where every candidate violates a floor. Consider TPE or pruning after the full-fidelity baseline exists. For pruning, first demonstrate that nested groups preserve good candidates and protected-slice results, then audit a sample of pruned candidates at full fidelity. [Random search](https://www.jmlr.org/papers/v13/bergstra12a.html) · [Hyperband](https://www.jmlr.org/papers/v18/16-558.html)

**Exit evidence.** A no-change replay agrees with the ordinary path. A changed knob reaches the intended decision. An injected failure after result publication and before state transition resumes with one committed result and one charge for the completed attempt. Invalid or infeasible candidates have explicit outcomes. Search can finish with no qualifying candidate.

## Task 4 — Verify one frozen challenger

- [ ] **Freeze the decision request.** Pin both configurations, policies, evaluator version, reviewed group assignments, target workload, practical improvement margin and coverage/precision floors. Confirm the contact target has improved in the specific trace cluster and check the disconfirming case named in the hypothesis. Protect already-correct contacts and monitor downstream shot, rally, winner and accepted-score regressions where labels support those claims.
- [ ] **Separate access and feedback.** The independent evaluator resolves the sealed cohort. The runner receives only the authorized media inputs, and the evaluator retains labels and raw confirmation artifacts outside coordinator and agent storage. Score the same reviewed groups for both versions. Treat the cohort as spent for future confirmation once its outcome informs a new candidate. Reject candidate/hash mismatches and stale evaluation policies. [Adaptive holdout reuse](https://arxiv.org/abs/1506.02629)
- [ ] **Apply the predeclared acceptance rule.** The release metric is recall on eligible reviewed contacts at a required precision floor. Accept only if the one-sided lower bound for paired recall improvement clears the worthwhile margin, the precision lower bound and required slice coverage meet their floors, protected behavior stays within the accepted limits, and the named target satisfies its resource limits. Recompute paired statistics at the independent match-group level using a method specified before scoring. Report counts, denominators, abstentions and sparse groups. An all-correct but sparse sample needs a method that can express its uncertainty. Undefined precision, missing target measurements, or insufficient evidence for a required gate produces an inconclusive verdict unless a required limit has already clearly failed. A confirmed breach yields rejection. [Cluster bootstrap](https://doi.org/10.1111/j.1467-9868.2007.00593.x)
- [ ] **Measure the deployment path.** Compare trace and lean outputs on the same workload and record divergences in processed frames or event decisions. On the named target device record codec, resolution, concurrency, runtime and power profile, warm-up, repeats, end-to-end p95 latency, drops, throughput and peak memory. Report cached diagnostic throughput separately. [NVIDIA performance benchmarking](https://docs.nvidia.com/deeplearning/tensorrt/latest/performance/benchmarking.html)
- [ ] **Record the immutable decision.** Bind `verify.json` to the exact challenger, incumbent, cohort and policy. Store the human approval separately. If release integration is later authorized, check that the incumbent has not changed before choosing the new version and retain the prior version for rollback.

**Exit evidence.** Contract fixtures cover accepted, rejected and inconclusive decisions, repeated requests for the same sealed evaluation, insufficient independent groups, and an outdated approval. A real promotion claim uses fresh reviewed groups and the intended deployment device.

## Task 5 — Package the skill and measure agent value

- [ ] **Package the operator entry point.** Document `diagnose` and `status` for the diagnosis release. Add `tune` and `resume` when G3 is working, then `verify` after G4. Include a concrete invocation, the accepted evidence levels, artifact locations, and exact stop conditions. Keep scoring and orchestration in the module used by both the CLI and the skill.
- [ ] **Give the roles narrow records.** Diagnosis returns ranked clusters, case IDs and evidence gaps. Planning returns a falsifiable proposal with expected/disconfirming outcomes and a cost estimate. Search consumes an authorized space and numeric scores. Verify issues the deterministic verdict. Record prompts or policy-compliant summaries, model and reference revisions, token cost, sources and validated outputs. Keep media and restricted traces in project storage.
- [ ] **Route expensive changes explicitly.** Automatically run only approved fixed-weight parameter trials within budget. Proposed code/component changes use an approved isolated candidate, evaluation-data changes produce a new reviewed revision, and retraining requests carry a handoff with supporting evidence and estimated cost. A result tied to one evaluation revision cannot promote a candidate under another.
- [ ] **Run a portability and agent-value comparison.** Give a fresh operator a badminton project and a detector/tracker project with their own specs and scoring policies. Diagnose and resume both through the same coordinator. Compare a human-authored sweep, agent-assisted diagnosis, and an independent challenger review where needed on identical cases and budgets. Measure confirmed diagnoses, valid proposals, reproduced outcomes, wasted trials, and engineer time.

**Exit evidence.** A second operator obtains the same decision from the pinned artifacts. The independent pilot exercises a different scoring unit through real plugin selection and replacement. The skill identifies an unavailable capability and ends with the supported conclusion. Add agent roles based on observed benefit and cost.

## Verification commands and acceptance matrix

These are targeted commands for an authorized implementation environment after the named test files exist. Use the approved environment and existing dependencies.

```powershell
uv run --no-sync pytest engine/tests/test_vision_tuning_contract.py engine/tests/test_independent_pipeline_plugin.py
uv run --no-sync pytest sports/badminton/tests/test_contact_diagnosis.py
uv run --no-sync pytest engine/tests/test_vision_tuning_recovery.py
```

| Verification | Pass condition |
| --- | --- |
| Deterministic accounting | Same pinned evidence produces identical matches, per-stage counts and outcomes. The hand fixture reconciles every eligible reference and output. |
| Native path and cache | A plugin replacement changes normal host output and invalidates the affected cache. Scorer-only changes reuse valid observations. No-op trace and replay preserve the declared output. |
| Real diagnostic utility | A reviewer locates the cited canonical frames, agrees with the recorded stage evidence, and can see what would falsify the leading explanation. Both formats need reviewed evidence for claims about both. |
| Recovery and budget | Resuming reuses a completed result and settles its charge exactly once. Failed attempts are visible, budget exhaustion stops new dispatch, and all-infeasible trials cannot produce a promoted candidate. |
| Confirmation | A frozen pair, independent labels, sufficient match-level evidence, protected slices and measured device limits support the verdict. Promotion requires a human decision tied to those exact inputs. |

The immediate implementation target is the **G0–G2 diagnosis report**, with a small independent plugin fixture run through the same host path. No numerical target, device budget, or promotion threshold has been assumed from the historical anchor comparison.
