# Shuttle observation and flight masking

**ID** `badminton.shuttle` · provider `tracknet-v3` v4 · model
`tracknetv3@3.0` · schemas `badminton-shuttle-input:v1` /
`badminton-shuttle-output:v1`. Source pin:
`dd1f8d7722d66df5fba31344079612e6833bf8a4` (9 December 2026).
This is the first measured dependency after
[court calibration](court-calibration.md), not shuttle association, contact
inference or scoring.

## Application path and typed evidence

The generic `SessionRunner` loads the session profile, calls the selected
sport plugin's `create_session`, seeds from source observations, and gives
ordered canonical `DecodedChunk`s to `perceive` then `ingest`.
`BadmintonSession.perceive` calls `BadmintonPerception.process`. The
registered `ShuttlePort`/optional `DiagnosticShuttlePort` is resolved through
`Profile.components["shuttle"]` or the legacy `Profile.shuttle` choice;
`_load_shuttle` verifies the checkpoint snapshot and the adapter invokes
`TrackNetV3`. See `perception/components.py`, `pipeline.py`, `tracknet.py`,
`isolation.py` and `diagnostics.py` under the badminton plugin. Sport
knowledge stays there, not in the engine.

- **Inputs:** ordered, same-resolution BGR uint8 HWC analysis images, canonical
  frame indices (inclusive bounds) and rational proxy FPS, camera-shot IDs,
  optional content-continuity epochs when that separate provider is enabled,
  and one 512×288 uint8 flight mask per frame. Source-seek samples and their
  source PTS are warm-start evidence, not canonical observations. The actual
  windows consume the exact frozen proxy bytes; 30 fps multi-court, 60 fps
  doubles, 25 fps singles. Source/proxy SHA-256 and each canonical image
  digest are in the receipts.
- **Model input:** resize to 512×288 with INTER_AREA, convert BGR to RGB,
  divide by 255, pack NCHW float32 median background followed by 8 RGB
  frames (27 channels). Requested CUDA precision may change tensor dtype.
  Output is a sigmoid heatmap per frame, shape (batch, 8, 288, 512);
  finite and shape-validated. Windows never cross shot boundaries; pad
  short tails only in-shot, average overlapping votes.
- **Output:** list of `ShuttleDetection(x, y, conf) | None` aligned to
  frame positions; analysis pixel coordinates obtained by scaling the
  weighted centroid of the connected above-threshold component containing
  the largest allowed heatmap peak. `conf` is that raw peak support, not a
  calibrated probability. No detection is not an observed absence.
  `FramePerception.shuttle_xy/conf` records the admitted raw observation.
  Diagnostic summaries retain ranked unmasked peaks, support, centroid and
  area/spread, mask/threshold flags, selected peak, raw vs masked peak,
  entropy, background digest, window vote count and abstention reason.
  They are bounded summaries of the same forward pass, not separate inference
  or independently reviewed labels.
- **Consumers:** optional causal shuttle association is a separate provider
  with its own evidence status/selected candidate; it is not enabled by the
  plain Pascal VOD profile. The temporal engine consumes the associated
  selection if present, otherwise the raw point, with camera/reference
  validity and provenance separated. Interpolated trajectory, activity,
  contacts, shot labels, identities, winners and scores are later decisions;
  no raw peak is proof of any of them. A floor homography cannot establish
  an airborne shuttle's position in metres or its physical court ownership.

## Actual runtime and effective controls

The reference opt-in `gpu-pascal-vod` profile declares torch-cuda fp16,
batch 4, 512×288, seq_len 8, concat background, step 8 and threshold .5.
This run did not execute that GPU provider: CUDA initialization is blocked
by NVIDIA driver/library mismatch. The component diagnostic explicitly
selects torch-cpu fp32, batch 1, four Torch intra-op threads/one inter-op,
one OpenCV thread; other learned providers are disabled. Both paired arms
use the *same* installed, copied and registry-verified checkpoint
`TrackNet_best.pt` (136190877 bytes),
SHA-256 `df867641a02712b021f04548ff4b1208ddfdb47f629ab2094ceb978667e83b1a`.
Actual receipt: model `tracknetv3@3.0`, backend torch-cpu, device cpu,
dtype torch.float32, fallback false; PyTorch 2.14.1+cu126, OpenCV 5.0.0,
PyAV 19.0.1, Python 3.12.12. The manifest describes MIT code/checkpoints;
no new weights or external models adopted. CPU precision/batch results
are not proof of the CUDA provider's behavior.

| Effective setting | Meaning |
| --- | --- |
| `step=8` | Nonoverlap nominally; actual step clamped to checkpoint sequence length. Tail may overlap. |
| `seq_len=8, bg_mode=concat` | Checkpoint metadata; not independently controlled by the YAML params. Model dimensions are implementation constants (512×288), not a generic input-size override. |
| `threshold=.5` | Applied after flight masking to model heatmap; no calibration into probability. |
| `BackgroundModel(every=15, capacity=120, refresh=20)` | Every 15 frames sample RGB; keep up to 120 per shot, median refreshed after 20 new samples. Warm seed fills shot 0 from source-sampled frames. |
| `flight_region=bounded_upward_sweep_v1` (default) | Clip convex court floor to image, sweep upward by .35 image height, then dilate by round(.008 × heatmap width)=4 cells. |
| `vertical_columns_to_image_top_v1` (existing opt-in) | Same clipped horizontal/floor extents and dilation, sweep to image top instead; not 3D geometry or ownership proof. |
| `shuttle_rates` | Declared profile field; not read by this inference path. When a chunk has any main view, the model acquires all frames in shot-separated windows. |
| Diagnostics floor .1, top_k=8, ranges one inclusive 64-frame window per case | Observation only, not a lowered acceptance threshold. |

With no calibrated target presence, view is none, no shuttle inference if
all frames are replay/alternate. Where masks apply, non-main views get zero
masks, and emitted shuttle coordinates are withheld for those frames.
MAIN/REACQUIRING can still contain raw observations: authoritative
geometry is gated later by calibration VALID and usable camera context.
The evidence counts below distinguish eligible main view from valid-main.
A missing/failing model load degrades the stage with a reason, not a
substitute physical observation; Torch-CUDA can explicitly report CPU
fallback. Other stages remain available. The actual profile and runtime
metadata, not the requested name alone, determine what ran.

## State lifecycle and cache

`_ShuttleAdapter` owns a per-session model and background. Warm-start seeds
shot 0; each detect call retains only backgrounds for shot IDs present
in that chronological call, samples current frames, recomputes medians
when due, then packs windows. Cut detector advances shot IDs. Optional
content barriers combine shot and epoch. Temporary heatmap accumulators
and diagnostics do not survive a call. Adapter reset reinitializes background
with the same settings; close releases the model. Calibration installation
resets court/camera/people/association/content state, not automatically the
raw detector weights or background; fresh sessions re-seed. A format
decision changes the downstream format/temporal boundary and tracker
state but TrackNet itself accepts singles, doubles and unknown and does
not infer roster or identity. This diagnostic has no roster binding,
no format decisions (unknown), and does not call ingest. Do not reuse a
seeked diagnostic instance as a chronological match analysis.

State restoration is recomputation in frame order. `requires_sequential_perception`
is true; runner segment msgpack files in the session's perception directory
are diagnostic only, not snapshots of private background/tracker history.
Codec v26 carries frame observation and diagnostic provenance, camera/view,
and isolation identity. `_isolation_id` includes normalized court H/reference
ID, mode, fixed-camera verifier identity when applicable, loaded model and
runtime checkpoint digest, component contract/configuration/fingerprint,
pipeline fingerprint, effective profile (including mask policy), frame size,
FPS, format decision and domain/identity policy. Component construction
identity includes media source SHA, size and FPS. Source/proxy SHA and exact
BGR hashes are independently bound in this experiment (do not equate a
session cache pathname with a content hash). A changed checkpoint, geometry,
format or mask configuration changes identity and requires dependent
recomputation; old accepted evidence stays intact. The optional ONNX
export has a separate checkpoint/source code/Torch/Python/export-contract
key; not used here.

## SHUTTLE-001 — high clear rejected by a bounded image prior

Baseline frozen under `shuttle-component-cpu/` in the court verification
run. Model and full warm-start ran on the existing application path with
the same source samples and court reference; canonical windows are the
same as the verified court comparison. These are fresh, isolated
window-local probes, not complete chronological runs from frame 0. Model
receipts distinguish measured, rejected and missing observations.
Do not use them for end-to-end contact or score metrics.

Doubles frames 4213–4227 (15 consecutive VALID main-view frames, 0.25 s
at 60 fps) contain a moving white object above the net consistent with
the high shuttle arc. The full-resolution rejected-peak overlays at
4213, 4216, 4219, 4222 and 4227 show its location on the steel-wall
background left of the clock. TrackNet has high raw support **0.647–0.713**
yet mask-rejected support **0.154–0.439**; all below .5. The raw candidate is
above the bounded flight hull, not absent from model output; the model is
not the immediate cause of the gap. Frames 4209–4212 and 4228–4231 also
show centroid truncation at the mask edge. These visual checks are
diagnostic, not independently reviewed physical coordinate labels.

**Falsifiable intervention:** change only the already registered
`flight_region` parameter to `vertical_columns_to_image_top_v1` on a
fresh copy of the isolated CPU diagnostic profile. Preserve the same
weights, threshold, window policy, warm-start, thread budget, source and
proxy inputs, other providers and court calibration. Expect the 15
high-flight candidates to survive, without admitting alternate views or
changing existing singles/multi-court selected points in these fixed
windows. The paired comparison asserts exact source/proxy/frame hashes,
court state rows and calibration, checkpoint/runtime, background digests,
raw peak, entropy, candidate coordinates/support/spread and vote counts.
It deliberately excludes the two mask/selection-dependent diagnostic flags
from raw comparison. This verifies summarized raw evidence parity, not
every heatmap tensor byte.

| Case | Total canonical frames | VALID main | Raw admitted on VALID main, default → opt-in | Abstentions on VALID main, default → opt-in | View/geometry excluded |
| --- | ---: | ---: | ---: | --- | --- |
| Multi-court 896–959 | 64 | 62 | 27 → 27 | 35 below threshold → 35 | 2 reacquiring |
| Doubles 4200–4263 | 64 | 54 | 39 → 54 | 15 mask-rejected → 0 | 8 alternate/Lost + 2 reacquiring |
| Singles 1500–1563 | 64 | 62 | 61 → 61 | 1 below threshold → 1 | 2 reacquiring |

No other selected points changed on the two controls. Doubles: all 15 lost
observations recovered as raw model evidence, plus eight nearby centroid
adjustments (one on REACQUIRING at 4209; not valid geometry). Raw accepted
on all views was 27/64 → 27/64, 41/64 → 56/64, 63/64 → 63/64
respectively. All eight alternate frames still withhold shuttle. The
intervention fixed the immediate image-mask rejection on this exposed
window, with no claim of match-level recall, precision, attribution or
contact accuracy. Paired CPU perception (including court tracking and
diagnostics) took ~9.1–10.3 s per 64-frame window; not a GPU benchmark.
Focused flight-region, diagnostics and perception provenance checks:
**55 passed (6.23 s)**.

The multi-court diagnostic also reveals a separate **unresolved association**
failure cluster, unchanged by the flight-region control: consecutive
selected peaks jump 212.6 px at 911→912, 262.9 at 943→944 and 273.2
at 945→946; frames 944–945 choose a near-net/right-side competing peak
as another upper moving candidate remains. It may be another shuttle
or clutter; no physical attribution justified. Singles has a 100.8 px
jump at 1547→1548; a large displacement alone is not proof of a wrong
detection. These are hypotheses for a later component, not a reason to
lower thresholds or fabricate a trajectory now.

**Disposition:** evidence supports an opt-in experiment on low-angle
high-flight scenes only. Default flight mask and all production profiles
remain unchanged. Before changing a default or rolling out: recover CUDA
in an authorized maintenance window, prove both GPU arithmetic operations,
rerun matched fp16/batch4 chronological windows using the installed
checkpoint, review independent matched positive/negative labels including
crowd lights, side courts, replays and high clears. Report observed
precision/recall with localization tolerance and abstentions. If an
image-column expansion admits adjacent-court objects or hurts reviewed
precision, reject it or add bounded evidence-gated policy rather than
globally widening ownership. The separate [shuttle association diagnostic](shuttle-association.md)
was run without promoting the upstream mask candidate. Player observations
and identity follow once this boundary is accepted; keep uncertain contacts,
shots, names and scores unresolved.

## Evidence locations

Run root (relative to task worktree; ignored local archive):
`artifacts/benchmarking/vision-pipeline-court-20261209/published-dd1f8d7-20261209T135523Z/`.

- `shuttle-probe.py`, `shuttle-probe.log`, `shuttle-component-cpu/summary.json`
  and per-case `receipt.json`, `frames-START-END.jpg`, rejected
  `mask-FRAME.jpg`; exact loaded model pinned from a copy of existing assets.
- `shuttle-upper-flight-probe.py`, `shuttle-upper-flight-probe.log`,
  `shuttle-upper-flight-cpu/summary.json` and per-case receipts/overlays.
  Compare doubles `frames-4208-4215.jpg`, `frames-4216-4223.jpg`,
  `frames-4224-4231.jpg` across both arms. Green cross is admitted raw point,
  yellow circle mask-allowed candidate, red circle mask-rejected candidate.
- `compare-shuttle-flight.py`, `shuttle-flight-comparison.json` and
  `shuttle-flight-comparison.log`; `shuttle-focused-tests.log`.
- No ingestion, contact classification, identity or scoring export was
  performed. No modifications to production sessions/jobs/weights or
  prior evidence. No new code, model or threshold shipped.
