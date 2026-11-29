# Badminton AI — Doubles Development

This branch (`shree-doubles`) is the dedicated development branch for improving doubles shot detection, four-player attribution, and player-specific analytics.

## Current focus: human-annotated shot detection benchmark

Some physical racket–shuttle contacts are being reported as multiple shot events by the detection pipeline. Our objective is **one physical contact = one shot event**, without suppressing genuine rapid exchanges in doubles.

The rally detector and existing rally boundaries will remain unchanged.

### Data and annotation

Use the existing 24-rally doubles sample and preserve the original pipeline output as a baseline.

1. Review every rally in the Doubles Lab annotation UI.
2. Confirm genuine shot timestamps, hitter, shot type and outcome.
3. Identify duplicate detections and record missed genuine shots.
4. Mark uncertain events as unknown rather than guessing.
5. Export the human-annotated CSV. If duplicate or missing-shot controls are unavailable, provide a separate list of rally IDs and timestamps.

The annotation application and GPU session data are maintained separately from this branch; the CSV and original predictions are evaluation inputs, not bundled assets.

### Improvement workflow

| Stage | Action |
| --- | --- |
| 1. Baseline | Preserve original predictions and fixed rally windows. |
| 2. Human review | Annotate all 24 rallies and export the reference labels. |
| 3. Comparison | Match predicted and reference contacts one-to-one using rally ID and a documented timestamp tolerance. Identify duplicates, missed hits, timing errors and attribution errors. |
| 4. Diagnosis | Inspect surrounding video frames, shuttle trajectory, racket/player proximity and candidate confidence. |
| 5. Implementation | Improve shot-event consolidation using temporal and contact evidence; retain the strongest supported candidate while preserving distinct rapid contacts. |
| 6. Validation | Reprocess the same rally windows and compare before/after metrics. Validate generalization on an independent match when available. |

### Evaluation metrics

- Duplicate detection count and rate (extra predictions matched to an already represented human contact).
- Contact precision, recall and F1 using one-to-one timestamp matching.
- Missed genuine contacts and timing error.
- Hitter attribution agreement on matched contacts, with unknowns reported separately.
- Per-rally failure examples and any genuine contacts incorrectly suppressed.

The 24-rally sample is for diagnosis and initial validation, not an independent generalization benchmark.

## Code boundaries

- `sports/badminton/src/bai_badminton/events/contact.py`: contact-event inference.
- `sports/badminton/src/bai_badminton/events/stroke.py`: stroke semantics.
- `sports/badminton/src/bai_badminton/events/rally_fsm.py`: existing rally logic; keep unchanged for this improvement.
- `engine/`: shared analysis infrastructure.
- `apps/`: API and web application.

Keep changes focused on shot detection and consolidation. Preserve original results, reviewed annotations, and unrelated pipeline behavior.

## Status

- Existing rally windows: available (24 rallies).
- Human annotation and CSV export: awaiting completed annotations.
- Duplicate-event diagnosis and implementation: pending reference data.
- Before/after benchmark: pending.
- Publication: commit validated changes to `shree-doubles` only; do not modify `main`.

