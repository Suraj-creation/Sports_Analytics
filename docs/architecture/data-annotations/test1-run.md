# Test 1 independent annotation pilot — 2026-12-10

## Worktree and source

- Branch: `Data-annotations` from main SHA
  `b0446e9bb0607d1c2deb241d4ff7fe2c8b9dc1b9`. Main unchanged.
- The retired `codex/vision-pipeline` worktree was removed after preserving
  existing artifacts and test evidence under
  `Sports_Analytics/artifacts/benchmarking/retired-vision-pipeline-20261210/`.
  Two Git worktrees remain: `Sports_Analytics` (main) and `Data-annotations`.
- Only Test 1 was used: unchanged original
  `../Sports_Analytics/data/benchmarking/test1/Test1_Full_rev.mp4`, previously
  downloaded from the supplied Drive (file ID
  `1vR71QTkUYEGWy4PjXa5vfMdJEXt_OwLn`). SHA-256
  `877c6d39d34ccfb302865ed44f7e08949b0f72be2833f71777066f837e6b8bd6`,
  1,026,166,541 bytes. 1920×1080, 30 fps, 17,268 presentation frames, 575.6 s.
  Source PTS 0..8840704, timebase 1/15360, CFR verified. Repeated images and
  editorial skips exist. Neither the original full broadcast nor Test 2+ was
  downloaded. Scoreboard identifies An Se Young vs Ratchanok Intanon,
  2021 YONEX Thailand Open quarterfinal.
- Artifacts: `artifacts/benchmarking/test1-ground-truth-20261210/` in the
  new worktree. All source media, full resolution frames, overlays, public
  labels, proposals and logs are private local ignored evidence, not pushed.
- GPU NVML driver/library mismatch persists (loaded 580.178.04 vs installed
  580.196.07); no reboot or production changes. Bounded CPU extraction, court,
  alignment and independent MediaPipe pose/segmentation completed.
- Research checkouts outside project, temporary MediaPipe 0.10.21 isolated
  environment and official model hash preserved. No production pipeline
  imports, model caches, session outputs or application results used as labels.

## Real results

| Layer | Count | Evidence level |
|---|---:|---|
| Native source frames | 17,268 / 17,268 | Complete indexed and hashed; all JPEG hashes and 39 original decoded BGR samples verified. |
| Court geometry | 1 visual anchor; 16,984 / 17,268 template-matched frames; 284 withheld | Single source review at frame 1200 and guarded pixel propagation; not dense court gold. |
| Player boxes | 32,296 candidates, 16,337 frames with candidate | Independent static-background proposal; no stable ID guarantee. |
| Pose + masks | 31,228 detections/masks across all 17,268 processed frames; 14,901 frames with 2 poses | Independent MediaPipe proposals. One manually inspected pose/mask example with two players. |
| Foot/ground movement | 17,799 position rows; 15,241 0.2-second speed proxies | Per-side pose-foot projection, gated by accepted rally anchors, court, visibility and contiguous frames. Not measured true speed. |
| Shuttle | 341,869 heuristic candidates on 14,844 frames | Not selected trajectories and not gold. Direct reviewed sample frames 1194–1240: 44 visible / blurred, 3 ambiguous. |
| Racket | 1 direct frame with far racket head/grip approx; near ambiguous | No dense racket reference or 3D speed. |
| Displayed scoreboard | 56 source-crop representatives read; 15,281 stable matched frames, 1,987 unavailable/transition/unstable | 56 single-review observations, others propagated. Score display is not inferred point truth. |
| External human stroke data | 75 original-broadcast rallies, 663 rows (one invalid timestamp rejected) | Same match, not same video timeline. |
| Rally alignment | 37 candidate mappings; 32 visually anchor-matched, 4 partial, 1 rejected; 38 unmapped | Three anchor views each reviewed; source temporal offsets still approximate. |
| Stroke alignment | 384 proposals; 362 in anchor-matched rallies | External human class/hitter evidence; not exact contacts. Remaining proposals retain explicit status. |
| Complete direct rally review | Game 1 rally 2, 13 impact intervals, start/end, terminal reason, winner, score transition | Single frame-by-frame source visual review corroborated by independent human stroke labels. Requires second independent review for gold. |

The attached match is a highlights edit, not all 75 original rallies. Score
jumps (e.g. 1:1 to 1:3) and close-ups are actual source evidence. Do not
reconstruct absent points. For other rallies first/last aligned hit frames are
not verified start/end; unknown stays null.

### Reviewed single rally: game 1 rally 2

- Serve impact 831–833 (27.7–27.767 s), last racket contact 1231–1232
  (41.033–41.067 s), net collision 1233–1235, terminal floor touch
  1250–1251 (41.667–41.7 s). 13 shots: long serve, drop, lob, smash,
  return net, net shot, lob, drop, net shot, lob, drop, net shot, push.
  Source cropped time-local evidence reviewed for all 13; class ontology
  independently from ShuttleSet. Ambiguous subtypes remain unadjudicated.
- Winner An Se Young; source shuttle rebounds on Intanon's side after net
  fault, prior scoreboard 0:1 and subsequent 1:1. Last stable old display
  frame 1317; first stable new display 1328. Do not equate this score delay
  with application latency. Exact subframe hit timing cannot be observed.
- Manual shuttle sample covers 47 contiguous frames around the two final
  contacts; visible blurred points include explicit larger uncertainty.
  True shuttle speed is not observable from this monocular 30 fps video.
- Manual approximate court/pose/player silhouette/foot/racket at frame 1200:
  source-bound review crops and polygons; no unobservable joint guessed.

### Quality control, not model claims

Real independent proposal QA against reviewed sample:
- Shuttle heuristic rank-1 within 10 px: 18/44 (40.9%); any retained
  candidate within 10 px: 36/44 (81.8%). 6 reviewed visible frames produced
  no proposal. Three ambiguous frames excluded. No exhaustive negatives for
  whole video; no false-positive rate claimed.
- Player proposal box IoU 0.957 / 0.889 for far/near at frame 1200; body
  mask IoU vs approximate reviewed polygons 0.748 / 0.792; joint mean pixel
  errors 5.27 / 8.58 on 11 / 12 visible joints. Single example only.
- Raw aligned timestamps miss the directly reviewed interval by mean
  4.69 frames (156.4 ms), max 9 frames; only 3/13 within 3 frames.
  This is why transferred times cannot be exact ground truth. Reviewed
  contact intervals supersede only these 13 times.

Source validation passed: all 17,268 PTS and JPEG SHA, 39 independently
decoded original image SHA checks incl chunk boundaries, ordered/nonoverlap
label gates. 8 unit tests passed. No production pipeline benchmark was run;
testing the annotation system against its own outputs would invalidate the
purpose. Full gold approval is blocked by absence of a second independent
reviewer, dense manual shuttle/racket/pose/mask adjudication and unavailable
physical measurement for 3D speeds.

## File map

See `evaluation/annotations/README.md` for commands, field semantics and
detailed artifact paths. `research.md` and `evaluation-matrix.md` detail
the research and complete metric/eligibility matrix. `deliverable/` within
the run has the manifest, coverage, frame evidence, source-aligned stroke/rally
labels, movement proposals, contact review queue, validation and pilot metrics.
The review directory contains original-source contact sheets, including all
13 impacts for game 1 rally 2, court and manual pose proof. No unresolved
candidate is anonymously relabeled as gold.

## Next independent review stages (remaining, not claimed complete)

Freeze the pilot as diagnostic; use remaining contact-review queue plus native
frames for blind second reviewer. Resolve all mapped rallies at exact impact
intervals, manually label any source rallies with no external match, annotate
per-frame shuttle/racket/identity/joints/masks with review state, adjudicate
rally terminal events and score. Obtain genuinely uncut recordings for
frame-dense start-to-end assessment, without importing pipeline predictions.
Expand to match-disjoint singles/doubles/multi-court and real timebase/physical
speed ground truth before releasing a production benchmark.
