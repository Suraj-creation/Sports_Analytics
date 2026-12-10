# Diagnose pipeline failures

**Inputs.** Active pipeline map, pinned baseline, source-bound development labels, stage evidence and known constraints.

1. Check the measured population, timeline, tolerance and denominator first. Preserve reviewed negatives, genuine misses, unknown labels, unreviewed intervals and abstentions as distinct states. Compare only outputs the scorer's declared policy makes eligible.
2. Match events or objects deterministically at the chosen boundary. Work backwards from every missed reference, including those with no prediction ID. Work forwards from spurious or duplicate outputs. Show the first supported loss and any downstream recovery. Preserve evidence of expected passes and fragile near-threshold passes. Use source frames, artifact IDs, scene and calibration IDs, parent observations, decisions, reasons and confidence semantics.
3. Compare leading causes, including input quality, transient state, candidate suppression, timestamp alignment, integration, annotation issue and publication. Distinguish observed rejection from an explanation inferred by looking at a clip. Use a no-change replay before substituting reviewed input at one boundary. Record the substitution scope, state and selection; it measures downstream opportunity under that substitution. Test plausible coupled causes jointly when needed.
4. For multi-person events keep track episode, physical person, team and scoring slot separate. Evaluate resolved-only attribution and all eligible opportunities together. For a badminton contact, trace shuttle visibility and motion support, pre-suppression peaks, suppressor, target-court/body support, emit/retract, time match and team/person. Preserve singles/doubles scope and uncertain format. Label provider anchors and physical-contact review as separate policies.

## Use the funnel to choose the target

Start the badminton pilot with **eligible labelled hits → time-matched emissions → usable target-court player observations at the decision → side assigned → side correct**. Give counts and conditional denominators at each step, plus correct assignments over all eligible labels. Report unsupported or unknown observations, wrong and unresolved assignments, verified negatives and unmatched emissions separately. If another evidence path can assign a side, account for it separately and keep the observed-player branch nested. Use the selected sport policy for four-player individual and team attribution. Court-side assignment alone cannot establish either.

For unmatched labels, trace before emission through observed shuttle support, candidate generation, suppression, body evidence and finality. A missed match can be a late emission or several different upstream losses. Keep labels whose internal path is unobservable marked as such. Choose the first search target by supported loss, effect on the application, reachability and available reviewed data. Freeze its metric, denominator and protected error limits before seeing candidate scores. Candidate options include hit recall at a precision floor or joint contact-plus-attribution accuracy for an independently supported attribution cluster.

## Triage each cluster

| Route | Evidence needed before action |
| --- | --- |
| Tier A · reachable by settings | Name an effective, declared knob, the affected decision and how the available inputs reach it. Search only within its authorized bounds and [trace conformance](architecture-understanding.md#stage-trace-conformance). |
| Tier B · code or integration | A model swap using existing weights, missing instrumentation, faulty state or logic, or another change outside the knob surface. |
| Tier C · data or evaluation | Missing negatives, source binding, labels, representativeness, or disputed annotation/scoring for the claim. |
| Tier D · retraining | Evidence suggests a limit beyond current settings and viable fixed-weight approaches. Identify what extra training evidence could change the conclusion. |

When reachability is unknown, state the missing trace, labels or controlled comparison and keep the cluster out of parameter search. A Tier D recommendation belongs in a separate record. See [research and planning](research-planning.md).

**Output.** `diagnosis.json` when supported, or a structured report with per-stage counts, match and slice denominators, supported and unresolved divergences, evidence references, competing explanations, passing counterexamples, route and next experiment.
