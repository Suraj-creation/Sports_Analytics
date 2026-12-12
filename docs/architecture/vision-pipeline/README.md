# Badminton vision pipeline specification

Revision 1 describes the application at base commit
`7446b9093b92887ece33bd74bc21f5860dedd025`. The first component under active
investigation is [court calibration and camera geometry](court-calibration.md).
The rest of this page is the dependency map. Changes to any later component
need their own contract and evidence record. The published court candidate
was verified on the three exposed development recordings; the next measured
slice is [shuttle observation and flight masking](shuttle-observation.md).
CUDA remains blocked by the driver/module mismatch; CPU evidence is explicitly
separated from GPU inference and full-match validation. A diagnostic
[association trace](shuttle-association.md) found the existing optional
provider does not resolve competing-peak switches. The [Test 1 measured tuning iteration](test1-tuning-iteration-1.md) follows the
contact/acquisition loss funnel and records an opt-in, development-only
contact candidate. [Test 1 iteration 2](test1-tuning-iteration-2.md) records the
fresh full-backend paired run, exact-frame checks and remaining evidence gaps.
Local evidence has been consolidated; see [workspace layout](workspace-layout.md).

[Resume on the GPU server](resume-on-gpu.md) · [Main publication validation](publication-validation.md).

## Runtime path

The upload/acquisition path creates a session and canonical constant-frame-rate
proxy. `engine/src/bai_engine/runtime/runner.py` resolves the sport plugin,
prepares media, seeds the plugin with sampled source images, then passes ordered
`DecodedChunk` records through `perceive` and `ingest`. During analysis the
canonical frame interval is inclusive, and its clock uses the session's rational
proxy FPS. Source seek PTS and decoded source images have their own clock.
Perception packets, generation-scoped events and observation tracks supply the
API and review UI. See `engine/src/bai_engine/sport.py` and
`sports/badminton/src/bai_badminton/plugin.py` for the host and plugin contracts.

| Order / branch | Consumes | Produces and feeds |
| --- | --- | --- |
| Host media and warm start | Selected stream, source orientation, session profile | Source-derived seed images, canonical BGR chunks and timeline |
| Court and scene | Seed images and ordered chunks | Court-floor homography, camera pose/id, calibration state, scene/shot barriers and image-space ROIs |
| Shuttle, player and racket observations | Canonical images, ROI and scene gates, per-profile cadence | Heatmap peaks and associated shuttle observations, player boxes/poses/re-ID and racket estimates |
| Format and identity | Sustained target-court observations, explicit roster/format, track episodes | Singles/doubles/unknown, participant/team bindings and distinct scoring slots |
| Activity and contacts | Scene, observed shuttle motion, player/racket context and format | Play intervals and contact candidates with attribution, uncertainty and abstentions |
| Rally and strokes | Activity, contacts, tracked and observed evidence | Rally boundaries and stroke-family events, including unresolved labels |
| Outcome, OCR and scoring | Rally evidence, observed OCR values, format and rules | Outcome hypotheses, broadcast observations, accepted or unresolved points and score transitions |
| Analytics and review | Folded event ledger and tracks | Evidence-linked summaries, overlays and review actions |

`BadmintonPlugin.describe_pipeline` declares pipeline version 15 and the
configured stage graph. Fixed-camera calibration checks repeatable
court ownership before locking geometry. Court/scene is earlier in execution than the declared
component list and still directly constructed by `BadmintonPerception`.
`Profile.components` and the sport registry select the registered components.
Configuration defaults and an installed model catalogue entry alone do not
establish the provider that ran.

## Reference profile and evaluation

The opt-in `config/profiles/gpu-pascal-vod.yaml` selects TrackNetV3 Torch CUDA
for VOD shuttle observations, RF-DETR Small ONNX CUDA for player boxes,
OSNet-AIN x0.25 Torch CUDA for appearance, RTMPose-M ONNX CUDA for pose,
OpenCV racket geometry, RapidOCR v4 ONNX CUDA, and the rule stroke classifier.
The live and second-opinion shuttle choices are separate. Provider/backend,
checkpoint hashes and effective profile must be taken from each run receipt.
Court fitting itself uses OpenCV on CPU and has no learned weights.

Use the [maintained evaluation tools](../../../evaluation/README.md) and the
[evidence index](../../../evaluation/ground_truth_validation/reports/CURRENT_VALIDATION_INDEX.md).
Record reviewed populations, negative windows and split eligibility at each
component. Compare stage and end-to-end coverage separately. The first slice
checks source binding and court geometry on exposed development recordings.
It does not provide a new independent estimate of model, contact or score
accuracy.
