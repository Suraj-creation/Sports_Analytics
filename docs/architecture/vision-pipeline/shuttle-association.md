# Shuttle association — competing current observations

**ID** `badminton.shuttle-association` · registered implementation
`coobserved-static-hypotheses-v1` v4, model ref
`coobserved-static-hypotheses-v1@4`; actual output method
`coobserved-static-hypotheses-v2`, schema `badminton-shuttle-association:v3`.
Tested source `dd1f8d7722d66df5fba31344079612e6833bf8a4` (2026-12-09).
This experimental provider is optional, not the default Pascal VOD selection.
It is separately selected in the experimental repair profile. No production
profile or source behavior was changed.

## Actual contract and runtime

The generic runner is unchanged. `BadmintonPerception.process` resolves
the registered `ShuttleAssociationPort` (factory in
`perception/components.py`, implementation in `association.py`). It
requests bounded diagnostic candidates for every frame from the raw provider,
then calls `update` in increasing canonical CFR frame order. The exact
inputs are the frame index, composite (shot << 32 | content epoch), raw
analysis-pixel shuttle coordinate/support or None, diagnostic current
heatmap candidates, valid-view bit, and optional current image-to-reference
homography. This transform is only image registration, not 3D trajectory
or court ownership. Source seeks are not association observations.

The algorithm is NumPy CPU and weightless. The actual preceding model was
TrackNetV3 torch-cpu fp32, exact checkpoint SHA-256
`df867641a02712b021f04548ff4b1208ddfdb47f629ab2094ceb978667e83b1a`
(see [shuttle observation](shuttle-observation.md)). Same default bounded
flight mask, threshold, source warm seed, frozen court geometry, and exact
canonical windows. Only the association component is enabled; person,
pose, re-ID, OCR and temporal ingestion are not executed. Match format
remains unknown; no names, teams, contacts or scores asserted.

Output `ShuttleObservationEvidence` distinguishes raw coordinate/support
and current diagnostics from selected coordinate/support, selected candidate
rank/provenance, hypothesis and witness frames, observation status
(observed, missing, ambiguous, invalid), association status
(tracked, reacquisition, unknown, static_candidate, rejected), and reason.
The selected position is an exact current model observation or an
evidence-gated current alternative, never an interpolation. A raw point
with association unknown is not proven continuity. FramePerception retains
the raw coordinate even when no associated selection is admitted.

## Effective knobs and state

- Maximum 32 concurrent hypotheses, min motion sensitivity 3 registered
  image px/frame, 10 compact samples and 3 independent motion witnesses
  for static contradiction; history max(stationary_samples, min(120,
  ceil(fps))), max age ceil(2 × fps). The actual history/age are 30/60,
  60/120, 25/50 frames in the three recordings.
- Mandatory candidate floor .1, eight bounded candidates. For a current
  component to bind the raw masked argmax, its exact selected peak must
  be eligible and above the original model threshold .5. Below-threshold
  floor candidates can contribute context, not authorize a selected point.
- A compact hypothesis needs independently co-observed coherent motion
  before being treated as a contradiction. Only then may a single unique
  four-observation moving path/continuation populate an alternative;
  competing alternatives abstain. In all other cases the provider retains
  the current raw observation. No global nearest-neighbor identity proof
  or physical same-shuttle guarantee follows from that retention.
- Frame gaps, epoch changes or registration availability changes reset
  state. Invalid image view clears memory; unavailable diagnostic/registration
  clears continuity and preserves appropriate raw/unknown evidence. Explicit
  reset/close clears tracks, history/witnesses, moving footprints and
  primary memory. Checkpoint/restore are instance-owned deep copies; persisted
  perception is diagnostic only and chronological recomputation is required
  for restart. Calibration installation resets association. Format-neutral
  acquisition remains format-neutral; downstream temporal decisions reset
  on explicit/inferred format boundary, not from a detection count.
- Component metadata records provider version, actual runtime/model ref,
  configuration, format capability, source/size/FPS context and fingerprint.
  Perception codec 26 includes association schema, both raw and associated
  observations, calibration and isolation identity, profile, loaded model
  checkpoint, pipeline and format decision. Association parameter or model
  changes invalidate dependent results; preserve old baseline/receipt.

## ASSOC-001 — inconclusive peak continuity labelled tracked

Paired live CPU inference on the same three 64-frame diagnostic windows;
raw coordinates, raw supports, every raw diagnostic summary, pixel hashes,
calibration and runtime matched exactly. Comparison runs with one independent
component enabled, not a full chronological match from frame zero.

| Window | Valid main | Selected observations | Tracked | Reacquisition | Unknown | Invalid view (outside valid main) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Multi-court 896–959 | 62 | 27 | 23 | 4 | 35 | 0 |
| Doubles 4200–4263 | 54 | 39 | 32 | 1 | 21 | 8 |
| Singles 1500–1563 | 62 | 61 | 60 | 1 | 1 | 0 |

Counts tracked/reacquisition/unknown are on valid-main frames only; two
reacquiring geometry frames in each window are not in those counts. On
doubles, unknown includes 15 missing raw observations and six retained raw
observations whose masked peak did not bind an exact diagnostic component.
No raw/associated coordinate changes or new abstentions occurred in any arm.

In the multi-court window, the 911→912 (212.6 px), 943→944 (262.9 px) and
945→946 (273.2 px) jumps all retain `observed:tracked`,
`fresh_selection_retained`, no selection hypothesis ID or selection
witness frames. In the reviewed 943–947 sequence the upper and near-net
peaks alternate, then the upper peak returns. It is not justified to
promote either physical candidate to the correct same shuttle. Singles
1547→1548 also has a 100.8 px step, labelled tracked; large displacement
alone is not proof of error. The definition of tracked here is availability
following recent availability, not a proof of consistent physical identity.

The path in `CausalShuttleAssociation.update` only enters alternative
selection and abstention on a *proven static contradiction*; otherwise
`state = "reacquisition" if self._unavailable else "tracked"` returns
the raw coordinate. Existing motion acquisition consumes observed
tracked/reacquisition as a sampling hint. The temporal engine consumes
selected coordinates subject to its own geometry/temporal barriers and
contact evidence gates. Do not infer that a contact/result was actually
generated by this window: ingestion was deliberately not run.

**Disposition:** this unchanged-provider experiment fails to resolve the
specific suspected peak switches. It is evidence against using the existing
optional static contradiction provider as a general shuttle identity
solution. Separate observation and continuity semantics must remain
uncertain. Do not simply enforce a 100 px threshold: legitimate rapid
shuttle motion, contact reversals, frame rates and camera changes are
counterexamples. The next falsifiable experiment is reviewed source-bound
candidate paths/negative controls, including high-motion singles, doubles,
adjacent court and ambiguous multi-shuttle frames, then a bounded
continuity/abstention policy with raw provenance always retained. Evaluate
identity-switch rate, observation preservation and abstentions, not coverage
alone. CUDA parity for the upstream mask experiment remains blocked;
no default promotion or downstream score/contact tuning authorized by
these diagnostics.

**Focused regressions:** 53 passed (3.94 s), existing shuttle association
evidence, missing-association reconstruction, and motion acquisition tests.

## Artifacts

Run root relative to task worktree:
`artifacts/benchmarking/vision-pipeline-court-20261209/published-dd1f8d7-20261209T135523Z/`.
`shuttle-association-probe.py`, `shuttle-association-probe.log`,
`shuttle-association-cpu/summary.json`, each case's `receipt.json` and
`frames-START-END.jpg` (cyan ring is selected association, green cross
raw observation); `compare-association.py`, `association-comparison.json`,
`association-comparison.log`, `shuttle-association-tests.log`.
Baseline `shuttle-component-cpu/` unchanged. The new receipt is a
diagnostic supplement, not a replacement for the previous evidence manifest.
