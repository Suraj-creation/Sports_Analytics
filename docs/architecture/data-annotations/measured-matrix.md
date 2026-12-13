# Test 1 evaluation matrix and results

**Engineering review · 13 December 2026**

The frozen baseline found 10 of 13 contacts in the reviewed rally and made six extra contact calls. The final full-video tuning run found 12 contacts and made two extra calls. Contact F1 rose from **69.0% to 88.9%**, and overlap with the reviewed rally rose from **44.2% to 84.0%**. Shot classification and verified point scoring remain open. The later player-tracking trial recovered a usable box or fresh observation at 13 of 18 flagged frames in focused tests on the same video.

| Headline measure | Initial full run | Final full run |
|---|---:|---:|
| Frames processed and exactly aligned | 17,268 / 17,268 | 17,268 / 17,268 |
| Contact timing, true / false / missed | 10 / 6 / 3 | 12 / 2 / 1 |
| Contact F1 in the reviewed rally | 69.0% | **88.9%** |
| Best overlap with the reviewed rally | 44.2% | **84.0%** |
| Correct shot family on matched contacts | 0/10 | **1/12** |
| Reviewed scoreboard appearance clusters recovered | 34/56 | **38/56** |
| Accepted points | 0 | 0 |
| Offline CPU throughput | 7.36 fps | 4.91 fps |

## 1. What the initial matrix measured

The edited singles video is 9 minutes and 35.6 seconds long at 30 fps. An evaluation matrix puts the output of each stage next to independent evidence and states which samples count. The baseline used `cpu-dev` and processed every frame in 39 minutes 4.6 seconds. The direct review population includes one complete rally with 13 hit intervals, 44 visible or blurred shuttle samples, one frame with court, player, pose and racket annotations, and 56 scoreboard appearance clusters. Three ambiguous shuttle samples stay outside localization scoring. Separate approximate stroke anchors cover a broader part of the recording.

A predicted hit gets one match when it falls within three frames of one reviewed interval. Precision is the share of emitted hits that matched, recall is the share of reviewed hits found, and F1 balances the two. Rally and player-box IoU measure overlap divided by the union of the two intervals or boxes. A freshness flag means the player had direct evidence on that frame. An estimate can keep the earlier track visible. The original matrix also recorded the evidence gaps for named identity, dense masks, physical speed and verified point outcomes.

The initial court result was 4.84 pixels mean error across four corners. Both player boxes overlapped the source review well at frame 1200. Pose passed at 17 of 23 visible joints, and the shuttle was within 10 native pixels in 42 of 44 visible samples. The strongest measured weaknesses were contact timing, a rally split, unknown shots and incomplete scoreboard coverage. The original detailed baseline is preserved at the end of this report.

![Frozen baseline overlay at frame 1200](test1-evaluation-evidence/01-reviewed-court-and-players.jpg)

*Figure 1. Frame 1200 shows the original source review in green and the baseline production overlay in orange. The reviewed court, player and racket sample anchors the comparison.*

## 2. How Tune Vision Pipeline was used

I used Tune Vision Pipeline v0.1.2 to decide which case to investigate, where to intervene and what evidence would justify keeping a change. The skill guided the experiments. The production runner executed the models, and the frozen scorer computed the measured results.

| Skill step | What we did on Test 1 |
|---|---|
| Architecture and feasibility | Followed the normal upload path through scene and court eligibility, TrackNet shuttle detections, RF-DETR and RTMPose, candidate selection, rally and stroke logic, and RapidOCR scoring. Recorded which stages had direct labels and which had coverage diagnostics. |
| Diagnose the first failure | Froze the source, proxy, model artifacts and scoring rules. The no-change replay reproduced the normalized event chronology from 288 original perception packets. Traced missed hits backward to their earliest supported gate and false hits forward through selection and publication. Rereviewed 236 source JPEGs alongside the frozen labels. |
| Coordinate specialist checks | Compared the contact and rally traces, the source-only score-digit review, the racket and pose audit, and the shot-rule shadow checks against the same frame IDs. Kept the separately scoped findings with the original receipts. |
| Research and controlled tuning | Compared plausible fixes at the first affected boundary. The heatmap lattice supported a testable low-motion guard. ByteTrack's existing association behavior supported a track-continuity experiment. Candidate runs isolated association, contact eligibility, rally continuity, detector cadence, OCR and crop changes before integration. |
| Implement with safeguards | Added configurable badminton-stage changes and retained the same weights. Timing, probable physical evidence, tracker estimates, shot labels and accepted scores kept separate output states. |
| Verify and record | Paired cached replay with fresh prefix checks, froze the combined opt-in profile, and ran all 17,268 frames through the actual backend. Rechecked timestamps and the frozen reference. Later repeated the player component on six targeted windows and checked 77 additional frames around raw track-ID changes. |

The source-only rereview supported the existing annotations, so the same labels and tolerances were used for the full comparison. Inference received the video and its normal runtime inputs. The scorer received the independent labels afterward. Test 1 is an exposed development recording with a single reviewed rally. Validation across independent matches remains open. [Tune Vision Pipeline package](../../../skills/tune-vision-pipeline/README.md) · [Iteration 1 log](../vision-pipeline/test1-tuning-iteration-1.md) · [Iteration 2 log](../vision-pipeline/test1-tuning-iteration-2.md)

## 3. What failed, what changed and what the evidence shows

### Contact timing and physical evidence

**False airborne hits suppressed a real hit.** At frame 939 the shuttle was near the top of its flight. The old scoring rule ranked that candidate ahead of the real smash at frames 945–946. Candidate suppression kept the stronger peak and removed the neighboring hit.

**The fix uses observed motion before suppression.** On this analysis image, one native TrackNet heatmap cell spans 2.5 analysis pixels. The new guard withholds a candidate before suppression when both local speeds are within one cell per frame and a current racket-overlap exception is absent. Legacy scores and the suppression neighborhood are preserved. This removed the false calls at 939, 977, 1114 and 1215 and restored the real 945 hit timing. The physical-evidence assessment uses the same lattice as a separate sensitivity scale and preserves the distinction between probable and confirmed impact.

**The drop and serve failed at different gates.** The drop at 895–897 had missing raw shuttle observations at 896–900. Observed shuttle association and a current player box enabled the candidate at 894, one frame before the reference and within the allowed tolerance. The serve candidate at 831 was generated and then retracted when the provisional short exchange lacked an independent second witness. The final run continues to miss that serve. Airborne frame 997 and terminal floor frame 1251 remain false contact candidates.

**Increasing detector cadence helped physical support.** In a fresh paired prefix, running the player detector on every in-play frame instead of every third frame supplied current player observations at 961 and 1175. With the pose schedule held fixed, probable true impacts rose from three to five while timing stayed at 12 true, two false and one missed. The final full run retained those five probable impacts, zero confirmed impacts and zero reviewed false probable calls.

![Contact-timing comparison at frames 939, 945 and 1251](test1-evaluation-evidence/02-contact-before-after.jpg)

*Figure 2. The airborne apex at 939 is withheld and the smash timing at 945 is recovered. The floor contact at 1251 remains a false racket-contact candidate. The orange cross marks the raw shuttle prediction.*

### Rally continuity and the terminal floor event

**The video contains a real gap in shuttle visibility.** The shuttle leaves the image for 41 frames, from 1024 through 1064, during one continuing rally. The baseline broke the rally into 891–1023 and 1066–1251.

**The fix connects observed exit and reentry.** The rally tracker uses the observations on both sides of the gap and the unchanged scene to keep one bounded interval. The final interval is 891–1260 against the review at 831–1251. IoU rose from 44.2% to 84.0%. The final run still starts 60 frames late and ends nine frames late. Frame 1251 entered the contact rules while the rally was still active, so a terminal-only toggle could not reach it. Later image jitter also left the rest-point evidence insufficient for a verified outcome.

![Last observation, visibility gap and return of the shuttle](test1-evaluation-evidence/03-rally-shuttle-gap.jpg)

*Figure 3. The orange marks show the last raw observation at 1023 and the first observed return at 1065. The gap frame has no raw shuttle position.*

### Shot classification

**Timing improved faster than shot-family recognition.** The final full run had enough evidence to resolve four of 12 matched known-family contacts. It classified the lift at 1129 correctly. The lifts at 917 and 1015 were called drives, and the steep smash at 945 was called a drop. Eight of the matched contacts stayed unknown.

**The shadow test isolated a likely improvement.** At 945 the first two launch measurements were 1,429 and 1,202 analysis pixels per second. The longer fit was only 766. A short-launch rule with current overhead and trajectory evidence recovered the smash in the shadow test. It raised that prefix to two correct families out of 12. The exposed prefix lacked an independent true-drop control, so the final measured profile uses the prior classifier.

### Scoreboard reading and verified points

**The baseline often missed a reading opportunity.** OCR polled every two seconds and required an eligible main-camera view. Twenty of the 22 missed appearance clusters had no eligible scheduled read. A separate 2× crop experiment reduced exact reads from 6/11 to 3/11. The selected fix shortened the interval to one second while retaining the same model, parser and view gate.

**The full run read four additional appearance clusters.** Recovery rose from 34/56 to 38/56, and distinct displayed states rose from 32/39 to 33/39. Eligible correct propagated reads rose from 241/241 to 490/490. That denominator covers emitted reads on eligible frames. The source briefly shows 1:1 at 1326–1339, then the edit jumps to 1:3 at 1340. The final run still misses the reviewed post-rally state. A verified point requires a supported terminal event and winner binding. The final run accepted zero points.

![Source scoreboard at the brief 1:1 display and the following edit](test1-evaluation-evidence/04-broadcast-score-edit.jpg)

*Figure 4. Exact source crops show the 0:1 display, the brief 1:1 display and the cut to 1:3. The screenshot records the broadcast digits.*

### Court, pose, shuttle localization and racket detection

**The source review protected the working measurements.** The selected tuning changed acquisition and evidence handling. The paired matrix retained the 4.84-pixel court error, both reviewed player-box IoUs, 17/23 pose joints and 42/44 shuttle localizations. Fresh detector, pose and racket observations increased. Those counts measure how often the stages supplied output.

**The far racket remains unresolved.** At frame 1200 the correct wrist crop includes the blurred head, yet the edge detector produces no edges within the reviewed uncertainty circle. The near player's jersey letters pass the ellipse and shaft checks. That specific error stays visible in the report, and the reviewed far-head sample still scores as missing.

![Near-player jersey contour selected by the racket detector](test1-evaluation-evidence/05-racket-jersey-counterexample.jpg)

*Figure 5. The source crop and the corresponding detector overlay show the selected jersey contour.*

### Which experiments informed the final run

| Controlled experiment | Measured outcome and decision |
|---|---|
| Shuttle association alone, fresh 1,500-frame prefix | Contact F1 69.0% → 73.3%. The earlier drop candidate recovered. Six false positives remained, and raw shuttle localization held at 42/44. |
| Broad motion downweighting, cached complete replay | F1 fell to 47.1%, with nine reviewed misses and only 39/362 approximate external anchors. Rejected. |
| Narrow guard alone, cached complete replay and fresh prefix | Both reproduced 11 true, two false, two missed and 84.6% F1. This timing guard fed the combined profile. |
| Exit/reentry bridge alone, cached prefix | Best overlap reached 85.7% with a shorter endpoint. The combined full-run result is 84.0% with end frame 1260. |
| Wider diagonal guard, strict replay | Shifted the residual apex from 997 to 995 and lost three approximate anchors. Rejected. |
| Terminal-only switch and enlarged OCR crop | The terminal switch did not reach frame 1251. The larger OCR crop lost correct reads. Both stayed outside the final profile. |
| Combined candidate, fresh full backend | All 17,268 frames and source timestamps matched. Contact timing reached 88.9% F1 with the full metrics below. |

## 4. Final full-video evaluation matrix

The table compares the original CPU-dev run with the fresh iteration-2 backend run. The final profile is `experimental-test1-iteration2-full-v1`. Both processed the same media and used the same model artifacts and frozen evaluation protocol. The candidate completed in 58 minutes 33.6 seconds. The CPU throughput drop from 7.36 to 4.91 fps is part of the result. Both GPUs failed the CUDA check during these runs.

| Component | Metric | Frozen incumbent | Fresh challenger | Scope |
| --- | --- | --- | --- | --- |
| Media | Analysed canonical frames | 17268/17268 | 17268/17268 | Complete backend run |
| Media | Exactly aligned source timestamps | 17268/17268 | 17268/17268 | All source/proxy frames; rational PTS |
| Runtime | Execution time (seconds) | 2344.6 | 3513.6 | Offline CPU with trace; not live latency |
| Runtime | Throughput (frames/s) | 7.36 | 4.91 | Same video, actual CPU execution |
| Court | Mean corner error (native px) | 4.84 | 4.84 | Four corners in one reviewed frame |
| Court | Valid vs independent court proposals | 16941/16984 | 16941/16984 | Conditional diagnostic, not dense gold |
| Court | Valid court frames | 16941/17268 | 16941/17268 | Coverage, not accuracy |
| Player | Far player box IoU | 96.7% | 96.7% | One reviewed frame |
| Player | Near player box IoU | 89.7% | 89.7% | One reviewed frame |
| Player | Fresh detector frames | 4294/17268 | 14241/17268 | Coverage; not detection accuracy |
| Pose | Visible joints within 10 native px | 17/23 | 17/23 | 23 reviewed joints in one frame |
| Pose | Fresh pose frames | 4277/17268 | 4876/17268 | Coverage; not pose accuracy |
| Racket | Far racket head at frame 1200 | Not detected | Not detected | One approximate reviewed head; dense accuracy N/A |
| Racket | Current racket observations | 4084/17268 | 4669/17268 | Coverage; not verified racket contacts |
| Shuttle | Raw localization within 10 native px | 95.5% | 95.5% | 44 visible reviewed frames; 3 ambiguous excluded |
| Shuttle | Mean raw localization error (px) | 2.59 | 2.59 | Conditional on observed visible reviewed positions |
| Shuttle | Raw detection coverage | 11723/17268 | 11723/17268 | Presence of model output, not dense recall |
| Shuttle | Selected association within 10 native px | N/A | 95.5% | Same 44 points; not physical identity |
| Shuttle | Current associated observations | 0/17268 | 11622/17268 | Coverage; association may be unavailable |
| Movement | Comparable foot-projection rows | 4702/17799 | 16620/17799 | Model-to-model diagnostic only |
| Movement | Mean foot-projection disagreement (m) | 0.68 | 0.67 | Not physical ground truth or speed |
| Contact | All live candidate contact events | 364 | 382 | Unreviewed full-video events cannot be called false |
| Contact | TP / FP / FN (±3 frames) | 10 / 6 / 3 | 12 / 2 / 1 | 13 directly reviewed impacts in one rally |
| Contact | Precision (±3 frames) | 62.5% | 85.7% | One reviewed rally |
| Contact | Recall (±3 frames) | 76.9% | 92.3% | One reviewed rally |
| Contact | F1 (±3 frames) | 69.0% | 88.9% | One reviewed rally |
| Impact | Physically supported TP / FP / FN | 0 / 0 / 13 | 5 / 0 / 8 | Probable or confirmed; same 13 references |
| Hitter | Joint timing + geometric side | 4/13 | 11/13 | Side hypothesis only, not named identity |
| Hitter | Named hitter accuracy | N/A (no binding) | N/A (no binding) | No independent episode/name binding |
| Shot class | Correct on matched known families | 0/10 | 1/12 | Unknowns are not correct |
| Shot class | Resolved on matched known families | 0/10 | 4/12 | Coverage, not accuracy |
| Shot class | Joint timing + correct family | 0/13 | 1/13 | All independently reviewed known families |
| Shot class | Unknown stroke events | 364 | 265 | Explicit abstentions; full video |
| Rally | Best reviewed rally IoU | 44.2% | 84.0% | One reference interval: 831–1251 |
| Rally | Overlapping predicted rally intervals | 891–1023; 1066–1251 | 891–1260 | Inclusive canonical frame numbers |
| Contact | Matched approximate external anchors | 234/362 | 267/362 | ±10 frames, not exhaustive negatives |
| OCR | Exact direct representative reads | N/A | 1/1 | Only exact-frame observations; N/A if none |
| OCR | Exact eligible propagated reads | 241/241 | 490/490 | Conditional on emitted reads, not full score accuracy |
| OCR | Recovered appearance clusters | 34/56 | 38/56 | Same 56 reviewed clusters |
| OCR | Distinct displayed score states | 32/39 | 33/39 | Supplemental: unique (game, score pair) |
| OCR | Reviewed rally post-score seen | No | No | Not evidence of an accepted point |
| Score | Visible broadcast-score events | 215 | 473 | May repeat or omit states; not accepted points |
| Score | Rally winner slots assigned | 0 | 0 | Requires supported slot binding |
| Score | Accepted points | 0 | 0 | No full-match accepted-score denominator |
| Dense evaluation | Identity / masks / physical speed / live latency | N/A | N/A | Insufficient independent reference |

The direct timing, rally, shot and physical-contact rows refer to a single reviewed rally. The court, box, pose and racket rows use their own reviewed sample. The external anchors are approximate and use a ±10-frame tolerance. An N/A entry indicates insufficient eligible evidence. [Full paired CSV](measured-matrix-iteration2.csv) · [Measurement contract](evaluation-matrix.md)

## 5. Player detection and tracking follow-up

The subsequent player-only baseline audit read all 17,268 archived frames. It found 18 valid main-camera detector frames with fewer than two fresh players. I ran the real RF-DETR detector and registered tracking component on six targeted windows. The 1,193-frame paired comparison uses post-warm-up frames on the valid main view. These results describe the later opt-in component trial. The end-to-end matrix above remains the full-video result.

| Problem | Fix and replay outcome |
|---|---|
| Overlapping athletes leave a below-threshold box, for example f2812 at 0.328. | Keep the primary 0.35 floor. A weaker box can hold a recently seen track for up to 0.25 s when it uniquely agrees with the earlier box and passes court checks. The replay produced 11 explicitly estimated holds. |
| At f6127, the tracker already owned the far player's 0.639 box. An unassigned 0.466 upper-body box inside it made the freshness check ambiguous. | Preserve the actual detector-row index returned by ByteTrack. Ignore the weaker contained duplicate only when it has no track owner and the selected row is otherwise unique. This restored one genuinely fresh observation. |
| At f2192, the near athlete reached the detector crop boundary and the primary crop cut across the body. | Expand the affected edge by up to 40 analysis pixels for one retry after a recently observed track disappears. Use the result only as an estimate for that same track. The wider crop recovered the player at model score 0.899. Limiting retries once per track gap cut eight extra forwards to two with identical tracking output. |
| Five overlap frames still lack a usable second-player observation. | f2811, 2815 and 2816 lacked a usable weak proposal. Two weak choices competed at f2813. The strong-observation lease expired before f2817. The trial preserved these uncertainty states. |

| Player-only metric | Incumbent replay | Final component trial |
| --- | --- | --- |
| Paired detector frames | 1,193 | 1,193 |
| Frames with two boxes, including estimates | 1,176 | 1,188 |
| Frames with two fresh player observations | 1,175 | 1,176 |
| Extra-box frames | 0 | 0 |
| Weak-evidence holds | 0 | 11 |
| Crop-edge holds | 0 | 1 |
| Frame-1200 IoU, far / near | 96.74% / 89.66% | 96.74% / 89.66% |

The final profile also matched the incumbent box and freshness results on all 77 additional control frames around raw track-ID changes. Some edits keep the same camera while players instantly change position. Those are boundaries for identity inference. All 511 focused regression tests passed, with one optional fixture skipped. The tracking patch was measured in an isolated worktree and has component-level CPU evidence.

![Player-tracking before and after for three diagnosed cases](test1-evaluation-evidence/06-player-tracking-replay.jpg)

*Figure 6. Frame 2192 shows the crop recovery, 2812 shows the weak-evidence hold, and 6127 shows the recovered fresh match. Green is fresh, and amber indicates an estimate.*

![Occluded player with no second usable observation](test1-evaluation-evidence/07-player-tracking-occlusion.jpg)

*Figure 7. At frame 2815 both outputs retain one fresh box. The far athlete remains unresolved under the tested policy.*

## 6. Verification record and remaining gaps

| Record | Verified identity or scope |
|---|---|
| Source video | `Test1_Full_rev.mp4`, SHA-256 `877c6d39d34ccfb302865ed44f7e08949b0f72be2833f71777066f837e6b8bd6` |
| Canonical proxy | SHA-256 `9fa38ce485607e19e0f0069d842aa96774f0509022e410c61085a3acdb44721f` and all 17,268 rational timestamps verified |
| Baseline implementation | `b0446e9bb0607d1c2deb241d4ff7fe2c8b9dc1b9` with `cpu-dev` |
| Full-run candidate | Tested from base `7346c5af8cacfb3c17517a4dc344221958fc83ab` plus recorded development changes. Later commit `29e0e7198e58babcaaa4425e7745f33e2f4e6455` matches the 102 pinned runtime, runner and profile files. |
| Player-tracking follow-up | Local trial from `82a941ead3f6745d872a6d15ddae6032b60ac7b0` with the opt-in tracking patch. The final profile digest is `de19d1110a4be2d5be3f3228eff9666b2ecfad850a3d51d9ff13512bf184272b`. |
| Primary evidence | Full-run paired scorer `paired-full/paired-matrix.json`, frame audit `paired-full/paired-failure-trace.json`, later CPU tracking replay `paired-tracking-results.json` and `track-reset-controls-result.json`. |
| Reproducibility and verification | Exact timeline, frozen labels and output receipts match. Archived package checks include 115 focused tests and 14 annotation tests for iteration 2. The tracking follow-up has its separate 511-test result. |

The established gains are in contact timing, rally continuity and some visible score and player coverage. Reliable shot families, opening serve, terminal classification, verified point scoring and full-match tracking accuracy remain open. The report preserves the distinction between geometry-side hypotheses and named identities. Both candidate profiles are opt-in development evidence on Test 1. Independent recordings and live performance remain separate validation needs. [Ground truth dataset](test1-ground-truth-20261210.zip) · [Publication verification](publication-validation.md)


## Original archived Test 1 baseline (2026-12-10)

**Run status:** analysed. **Code:** `b0446e9bb0607d1c2deb241d4ff7fe2c8b9dc1b9`. **Profile:** `cpu-dev`. **Analysed:** 17268 frames.
This is a real evaluation against frozen source-bound single-review evidence and separate external alignment diagnostics; **not a certified full-match gold benchmark**. No annotation was provided to inference.

| Component | Reference population | Measured result | Evidence limit |
|---|---|---|---|
| Source/canonical identity | exact rational PTS / complete source frames | 17268 | verified source/proxy media; no time offset fitted |
| Court geometry | 4 reviewed native-image corners | 4.84 px mean error | single-frame approximate visual reference |
| Court coverage | independent anchor pixel-match proposals | 16941/16984 | diagnostic agreement, not fully reviewed court truth |
| Player detection | reviewed two boxes at frame 1200 | far: IoU 0.967, near: IoU 0.897 | exact current detection freshness separately recorded |
| Pose | 23 manually visible COCO joints in one frame | 17/23 within 10 px | single-frame sample only |
| Player segmentation | no production instance mask in packet | N/A | not a measured failure rate |
| Shuttle localization | 44 directly reviewed visible positives | 42/44 within 10 px; mean 2.59 px | 3 ambiguous excluded; no unreviewed negatives |
| Shuttle association | current observed association frames | 0 | association unavailable in this profile if no results; not localization recall |
| Racket localization | far racket head at reviewed frame 1200 | not detected | raw current ellipse only; no dense racket truth |
| Contact timing | 13 reviewed impacts, ±3 frames | 10 TP, 6 FP, 3 FN; F1 69.0% | kinematic candidate event evaluation; physical confirmed separately |
| Shot class | known native12 families of matched contacts ±3 frames | 0/10 correct; 0 resolved | unknown is an abstention and not correct |
| Named hitter | independent named episode mapping | N/A | no roster binding; track/slot not person identity |
| Rally boundary | one fully reviewed active interval | best IoU 44.2%; 2 overlaps | last contact and terminal floor touch separate |
| Point outcome | reviewed rally; predicted overlapping rally point events | 0 | named winner/point evaluation unavailable if no binding; no invented score |
| Scoreboard OCR | direct representative frames with emitted reading | 0/0 | no overlap is N/A, not 0% accuracy |
| Scoreboard OCR diagnostic | emitted reads at appearance-propagated stable frames | 241/241; 100.0% | not independently adjudicated per-frame labels |
| Score state coverage | reviewed representative appearance clusters | 34/56 | correct read within independently propagated cluster; not score transition accuracy |
| Reviewed rally score update | source-visible 0:1 → 1:1 interval | False | raw named score read within source interval plus one configured sampling period; not accepted point |
| External human stroke anchors | approximate timed anchors, ±10 frames | 234/362; recall 64.6% | external alignment diagnostic; unmatched predictions not false positives |
| Movement proxy agreement | unique current person detection vs independent model pose-foot proposal | 4702/17799; 0.68 m mean | not actual physical speed or verified body ground point |
| True shuttle/player 3D speed | no calibrated independent 3D or speed truth | N/A | cannot measure from this pilot |
| Offline end-to-end runtime | 17268 processed frames | 7.36 fps; 2344.64 s | CPU-dev only, not real-time capture latency |

## Contact timing: reviewed rally (13 impacts)

| Tolerance (frames) | TP | FP | FN | Precision | Recall | F1 | Matched mean error (frames) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 9 | 7 | 4 | 56.2% | 69.2% | 62.1% | 0.00 |
| 1 | 10 | 6 | 3 | 62.5% | 76.9% | 69.0% | 0.10 |
| 3 | 10 | 6 | 3 | 62.5% | 76.9% | 69.0% | 0.10 |
| 6 | 11 | 5 | 2 | 68.8% | 84.6% | 75.9% | 0.64 |
| 10 | 11 | 5 | 2 | 68.8% | 84.6% | 75.9% | 0.64 |

## Shot family at ±3 frames

| Native family | Reviewed support | Predicted | Correct | End-to-end recall | F1 |
|---|---:|---:|---:|---:|---:|
| block | 1 | 0 | 0 | 0.0% | 0.0% |
| drop | 3 | 0 | 0 | 0.0% | 0.0% |
| lift | 3 | 0 | 0 | 0.0% | 0.0% |
| long_serve | 1 | 0 | 0 | 0.0% | 0.0% |
| net_shot | 3 | 0 | 0 | 0.0% | 0.0% |
| push | 1 | 0 | 0 | 0.0% | 0.0% |
| smash | 1 | 0 | 0 | 0.0% | 0.0% |

## Direct contact matches (±3 frames)

| Shot no. | Reviewed interval | Reference family | Pipeline frame | Prediction | Error frames | Physical status |
|---:|---|---|---:|---|---:|---|
| 1 | [831, 833] | long_serve | — | missed | — | — |
| 2 | [895, 897] | drop | — | missed | — | — |
| 3 | [917, 920] | lift | 917 | unknown | 0 | insufficient |
| 4 | [945, 946] | smash | — | missed | — | — |
| 5 | [959, 962] | block | 961 | unknown | 0 | insufficient |
| 6 | [986, 988] | net_shot | 987 | unknown | 0 | insufficient |
| 7 | [1016, 1018] | lift | 1015 | unknown | 1 | insufficient |
| 8 | [1071, 1073] | drop | 1071 | unknown | 0 | insufficient |
| 9 | [1094, 1095] | net_shot | 1095 | unknown | 0 | insufficient |
| 10 | [1129, 1131] | lift | 1129 | unknown | 0 | insufficient |
| 11 | [1175, 1176] | drop | 1175 | unknown | 0 | insufficient |
| 12 | [1202, 1203] | net_shot | 1203 | unknown | 0 | insufficient |
| 13 | [1231, 1232] | push | 1231 | unknown | 0 | insufficient |

Physical-evidence-supported contacts at ±3 frames: 0/13, 0 predicted, F1 0.0%. Event status "confirmed" alone does not imply physical impact support.

Exploratory geometric-side attribution (not named identity): 4/4 resolved side hypotheses match; 10 matched impacts.

## Full/prefix coverage and evidence

| Measure | Count |
|---|---:|
| frames | 17268 |
| valid_court | 16941 |
| detector_frame | 4294 |
| any_person | 16979 |
| two_or_more_people | 16958 |
| current_pose_frame | 4277 |
| raw_shuttle_frame | 11723 |
| association_result_frame | 0 |
| selected_observed_association_frame | 0 |
| racket_current_frame | 4084 |
| independent_court_template_matches | 16984 |
| pipeline_valid_on_independent_template_matches | 16941 |
| contacts_total | 364 |
| contact_status_counts | {'confirmed': 364} |
| physical_contact_status_counts | {'insufficient': 364} |
| impact_reason_counts | {'observation_provenance_unknown': 364} |
| stroke_class_counts | {'unknown': 364} |
| raw_actor_binding_present | 0 |
| rally_end_count | 47 |
| rally_winner_slots_present | 0 |
| accepted_point_count | 0 |
| broadcast_score_events | 215 |

## Runtime trace

| Stage | Spans | Mean ms | p95 ms |
|---|---:|---:|---:|
| analysis | 1 | 2342582.57 | 2342582.57 |
| component_initialization | 1 | 6120.62 | 6120.62 |
| contact_candidates | 290 | 13.29 | 24.98 |
| court_and_camera | 288 | 397.42 | 676.14 |
| decode | 288 | 102.99 | 120.16 |
| media_preparation | 1 | 1224.14 | 1224.14 |
| ocr | 288 | 400.59 | 539.70 |
| perception | 288 | 7536.71 | 8708.93 |
| perception_persistence | 288 | 4.50 | 5.20 |
| player_detector | 4294 | 83.09 | 110.26 |
| players | 288 | 2593.43 | 3581.83 |
| pose | 4277 | 63.25 | 70.55 |
| racket | 16979 | 5.96 | 28.87 |
| rally_outcome | 47 | 1.97 | 3.47 |
| shuttle | 288 | 3936.12 | 4343.97 |
| shuttle_forward | 2319 | 442.15 | 494.71 |
| shuttle_preprocess | 288 | 258.48 | 412.39 |
| stroke_classification | 380 | 0.04 | 0.05 |
| temporal_ingest | 288 | 161.01 | 285.78 |
| track_persistence_and_transport | 289 | 13.93 | 17.00 |
| tracking | 4294 | 0.60 | 0.69 |
| warm_start | 1 | 27690.71 | 27690.71 |

Nested spans overlap; the elapsed time is the actual host wall time, not a sum of all stages.

## Not evaluable with this annotation pilot

- **identity_IDF1_HOTA:** no dense independent physical identity labels.
- **segmentation:** no production segmentation mask in packet schema and only single approximate source polygon.
- **racket_dense:** one reviewed head sample.
- **physical_shuttle_speed:** monocular 30 fps no calibrated physical trajectory.
- **player_speed:** independent speed proxies, not physical reference.
- **full_match_rally_precision_recall:** not exhaustive reviewed boundaries.
- **full_match_point_score:** edited source with omitted rallies and no adjudicated points.
- **tactical_accuracy:** no dense independent adjudicated tactical labels.
- **live_latency:** offline CPU VOD run, no physical capture clock.

## First downstream failure

In this CPU profile, TrackNetV3 produces accurate raw visible shuttle locations in the reviewed window. The selected association provider does not emit typed evidence. Current contact candidates therefore retain insufficient physical impact evidence (see the event payloads), which flows into unknown shot classifications and fragmented rallies. No acceptance of a point is manufactured from a visible broadcast score. Treat these as measured profile-specific observations, not a conclusion about untested CUDA performance.
See matrix.json for all tolerance matches, per-class confusion, exact evidence, the event export, and source-frame visual overlays.
