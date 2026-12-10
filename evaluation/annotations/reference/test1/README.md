# Test 1 — portable reviewed reference

This is the small, source-bound review dataset used in the December 10, 2026
annotation pilot. These are the original authored review records, not production
pipeline outputs. The files are copied byte-for-byte from the frozen local run.
They are **single-review pilot labels**, not a fully double-adjudicated golden
dataset. Missing or ambiguous labels must not be interpreted as negatives.

## Source identity

| Field | Value |
|---|---|
| Source filename | `Test1_Full_rev.mp4` |
| SHA-256 | `877c6d39d34ccfb302865ed44f7e08949b0f72be2833f71777066f837e6b8bd6` |
| Size | 1,026,166,541 bytes |
| Display frames | 17,268 |
| Resolution | 1920 × 1080 |
| Verified source frame rate | 30/1 fps |
| Source PTS time base | 1/15360 seconds |

Frame indexes are zero-based display order. Contact intervals are inclusive.
Image coordinates are native source pixels unless a field declares otherwise.
The exact source timestamps and visibility evidence remain authoritative.

## Included data

| File | Contents |
|---|---|
| `court/court-anchor.json` | Reviewed court corners and image-to-floor homography at frame 1200. |
| `verified/rally-1-2.json` | Reviewed rally context, start and terminal events, outcome and score. |
| `verified/rally-1-2-contacts.csv` | 13 source-reviewed contact intervals, shot families and evidence descriptions. |
| `verified/rally-review.csv` | Source anchor check for 37 external rally-alignment candidates. |
| `verified/shuttle-review.csv` | 47 reviewed frames, 44 visible/blurred shuttle positions and 3 ambiguous frames. |
| `verified/player-pose-racket-1200.json` | One source frame with approximate reviewed player boxes, mask outlines, joints, racket and foot labels. |
| `scoreboard/reviewed-representatives.csv` | 56 directly reviewed scoreboard representative frames, including separate unknown/transition status if applicable. |
| `reference/shuttleset/` | Upstream source provenance, license and checksums (not a redistribution of the upstream raw dataset). |
| `SHA256SUMS` | Integrity checks for the portable review records and attribution. |

Run `sha256sum -c SHA256SUMS` here to verify the reviewed files. The local
run's review images and source frame files are not committed. Evidence
filenames inside the records refer to the original run root. Read the
[dataset and evaluation guides](../../../../docs/architecture/data-annotations/README.md)
for field definitions and the measured results.

## Rebuild the private run

Use the exact source video supplied for Test 1, with appropriate access and
permission; the MP4 itself is not in Git. Follow the
[annotation tool instructions](../../README.md) to decode and create a separate
run root. Copy the `verified/`, `scoreboard/reviewed-representatives.csv`,
and `court/court-anchor.json` records to their corresponding locations,
checking the regenerated geometry and scoreboard cluster representatives
against the source before using them. Re-review all labels if the source
digest or evidence changes.

Retrieve the upstream same-match reference from [CoachAI-Projects at the
recorded revision](https://github.com/wywyWang/CoachAI-Projects/tree/45517f7d4cb936b03f3eabf939cc7959d39226fe/ShuttleSet).
The match directory is recorded in `reference/shuttleset/provenance.json`.
Use its `set1.csv`, `set2.csv`, plus `ShuttleSet/set/match.csv` and
`ShuttleSet/set/homography.csv` in the private run's `reference/shuttleset/`.
Also retrieve the upstream license and README. Verify the original checksums
in `upstream-receipts.sha256` against those retrieved files. The reference
comes from a different edit of the same match, requiring independent
source alignment; never compare its raw frame numbers directly to Test 1.

Large generated frames, per-frame detections, pose masks, model weights,
prediction stores, and original footage are intentionally not included.
The original complete local run and its archival evidence remain preserved.
