# Test 1 tuning — iteration 2

**Scope:** same edited singles Test 1 recording; no additional video, new weights,
training, production rollout, or edits to the frozen ground truth. The original
CPU-dev full run and [iteration 1](test1-tuning-iteration-1.md) remain historical
evidence. This is development on an exposed source, not independent match-level
validation. The new full comparison uses all 17,268 canonical frames and the
same original evaluation rules.

## Reference audit: labels versus implementation

Independent source-only rereview checked the original media SHA, all 17,268
presentation timestamps, the frozen label/protocol hashes, and 236 targeted
source JPEG hashes. All 13 reviewed contact intervals, 44 visible/blurred
shuttle positions (three ambiguous excluded), the approximate frame-1200
court/player/pose/racket reference and 56 scoreboard representatives were
consistent with the source. No labels were moved, deleted or admitted to make
the challenger score better. Some near-identical adjacent images are edited
or visually repeated but not byte-identical decodes; do not infer extra
shuttle motion or renumber the canonical clock.

The source scoreboard digit changes at 1325→1326, shows 1:1 through 1339,
then the edit skips to 1:3 at 1340. The prior conservative appearance interval
is still suitable for comparison. The separately saved source-only transition
supplement is **not** part of the frozen scorer. Baseline OCR 241/241 is
conditional on emitted reads in eligible appearance-propagated states, not
all frames or point truth. Its 34/56 appearance clusters correspond to 32/39
unique (game, score pair) states; these are different measurements.
Twenty of the 22 missed clusters had no eligible scheduled read. Compare the
new supplementary distinct-state measure without replacing the old denominator.

## First supported divergences and controls

| Source frames | What actually fails | Implementation or evidence boundary |
|---|---|---|
| 831–833 (27.70–27.77 s) | Valid early serve candidate is generated then retracted; not a grader error | `EvidenceRallyFSM` short-exchange gate: 818–850 provisional rally, only one independent contact witness, competing raw peaks at 842–843 and 848–850 invalidate exit/return proof. Do not globally extend timeout or invent a start. |
| 895–897 (29.83–29.90 s) | Raw outgoing shuttle observations 896–900 missing | Typed association's acquisition gives current player at 894, admitting a one-frame-early timing candidate within ±3; truly missing raw frames still unavailable. |
| 939 / 945–946 (31.30 / 31.50–31.53 s) | Slow apex outscored and suppressed true smash within NMS radius | Axis-cell pre-NMS motion eligibility removes unsupported apex before NMS, retains original numerical scores and the true smash. |
| 977, 1114, 1215 | Airborne apex candidates, not racket contact | Same guard suppresses original low-motion peaks; evidence-only assessment does not turn suppressed candidates into hard negatives outside reviewed scope. |
| 995–997 | Residual apex, neighboring scores compete | Geometric diagonal sensitivity suppresses f997 but makes f995 win and loses three approximate external anchors; rejected. Record one false event in this neighborhood, not a corrected label. |
| 1024–1064 | Shuttle leaves the image during one active rally; no camera cut | Evidence-aware rally tracklets recover the 41-frame exit/reentry gap with source observations on both sides, not invented coordinates or hits. |
| 961, 1175 | Coherent trajectory and swing but exact-current detector unavailable at cadence 3 | Full-frequency in-play **detector** acquisition, same pose cadence, supplies two more probable true physical impacts in fresh pair. |
| 917, 987, 1015, 1129, 1231 | Candidate present, missing/ambiguous observations in contiguous motion witnesses | `assess_contact_evidence` cannot claim physical impact; threshold drop would admit competing peaks and would not create a missing candidate at 1131. |
| 1250–1251 | Observed floor landing misclassified as candidate racket contact | Post-impact motion below cell but incoming motion above it; candidate emitted while FSM still in play, so terminal-only admission flag cannot reach it. Later rest proxy jitter prevents a strong floor outcome; preserve unresolved point. |
| 917, 945, 1015, 1129 (shot classes) | Short/long, speed and depth rules are insufficient under perspective | Actual `StrokeContext`: 917/1015 upward launches confused with drive, 945 steep rear overhead shot confused with drop, 1129 predicted lift correctly. Directional abstention removes one wrong long upward drive in prefix replay but adds no correct classes; it is not a measured classifier improvement. |
| 1200 (40.0 s, far racket and pose) | The blurred head is inside the correct current-wrist ROI, but Canny finds zero edges within the independent head uncertainty circle | Existing eligibility, 0.5 wrist score gate and right-wrist ROI all pass. Nearest edge 20.56 analysis px away; no head contour reaches ellipse/shaft gates. Exact detector replay matches cached outputs in both arms. Near-side accepted ellipse is visibly jersey lettering; the torso edges pass shaft occupancy, an unscored equipment-category error (near head is unreviewed). Six visible-joint distance misses remain at 10 px, some on manually inferred hip locations; no label relaxation. |
| 1084–1294 / 1325–1340 (score) | Native OCR acquisition interval, brief state and camera gate | 1 s cadence recovers more stable 0:1 raw/confirmed board observations, not the brief gated 1:1 state or a valid pre-serve board. The observed skip to 1:3 is not a legal one-point transition; no accepted point from it. |

### Controlled interventions, before the full scorer

1. **Registered contact composition** `contact-resolved-motion-evidence-v1@1`
   composes the tested 2.5 px per-frame contact eligibility guard with a
   separately declared 2.5/√12 px sensitivity used only to describe physical
   evidence. It does not revise the original score equation, NMS radius,
   candidate ranking, association, freshness checks or physical gate.
   The observation cell and sigma are analysis-pixel model-lattice
   sensitivities, not calibrated covariance or real-world speed. Input
   `WindowObs` is canonical contiguous frames, fresh/non-interpolated shuttle
   observation, participant/racket evidence and scene boundary. Output
   preserves existing contact schema v3; guard traces record abstention and
   admitted candidate references. Stateless and format-neutral; component
   implementation/version/parameters are included in existing fingerprints.
2. **Integration** uses typed co-observed shuttle association and existing
   `rally-evidence-tracklets-v1`, with no reconstruction and bounded observed
   exit/return. Strict source-bound 1,500-frame cached parity against the prior
   rally profile before adding guard: timing 11/6/2 → 12/2/1, probable physical
   2→3 correct, no reviewed false probable. Fresh integrated inference
   independently reproduces 12/2/1 and 3 probable true impacts, raw 42/44.
3. **Detector cadence** changes only in-play acquisition stride 3→1 with
   unchanged pose and idle/replay policies. Two fresh 1,500-frame arms used
   exact same model/source/proxy/warm-start seeds and code. Detector frames
   395→1,134, pose 393→393, raw and selected shuttle 42/44 each, valid court
   1,464 each. Timing remains 12/2/1; probable impacts 3→5 true, 0 false;
   all six probable trajectories and ±10-frame external anchor matches
   23/31 remain. One of 12 known families correct, four resolved and three
   wrong. More evidence is not automatically a good classifier.
4. **OCR cadence** changes only 2 s→1 s and keeps existing main-camera
   eligibility, parser and score acceptance. Direct stateful 1,500-frame
   actual CPU probe: 1/3→2/3 regional appearance clusters, 13/13 eligible
   challenger reads exact, calls 25→50 and OCR-only CPU time 56.5→115.3 s.
   No inferred or invented accepted point. Test remains separate from the
   final full combined run.
5. **Shot-launch shadow** required probable current impact, current direct
   overhead/rear geometry, supported short endpoint, and two coherent
   consecutive tracked downward intervals above the existing fast criterion.
   At frame 945 the initial 1,429/1,202 analysis px/s passes; the longer
   766 px/s fit had hidden the launch. One wrong drop becomes the reviewed
   smash in shadow: 1→2 correct among 12 matched, 3→2 wrong, eight unchanged
   unknown. No independent true-drop control in that prefix, and the
   corresponding approximate anchor is the same hit. Not enabled in the
   fresh full challenger; no claim of independently validated classifier.
6. **Rejected/negative controls:** geometry brackets recovered nine missing
   actor geometry contexts but emitted a wrong drive for a reviewed lift;
   terminal-motion admission toggle could not affect f1251 in active play;
   diagonal-cell guard shifted rather than fixed apex and lost three
   approximate anchors in strict full replay; changing 2× OCR resolution
   was already rejected. No thresholds derived by subverting the frozen label
   population or feeding it into the backend.

## Full verification protocol

Run the normal isolated upload backend through source probing and warm start,
fresh perception, sequential temporal ingestion, EOF flush, and durable
event ledger. Actual runtime profile `experimental-test1-iteration2-full-v1`
adds only the measured integrated providers, detector cadence and 1 s OCR
cadence. No original sessions, jobs, models, engine, default profile or
review artifacts changed. The new run and all staged prefix/negative controls
are under the private iteration-2 evidence root identified in the measured
report. Source, new profile and exact core file digests are frozen before
fresh inference; scorer and reference inspect outputs only. Recompute exact
rational-clock matching through every frame. Compare released metrics by the
same scope, preserve differences and abstentions, and record the CPU
throughput cost. Do not call this a delivery-floor or GPU measurement.

The loaded NVIDIA module 580.178.04 still mismatches the installed 580.196.07
driver/library; both real CUDA arithmetic attempts fail error 804. This does
not justify rebooting a shared production host. Full-run CPU numbers are not
live capture-to-score latency.

Independent dense identity, production masks, racket trajectories, calibrated
physical speed, exhaustive whole-match outcomes and match-disjoint singles/
doubles/multi-court generalization remain unavailable. No trustworthy
production acceptance is possible from one reviewed rally.

## Completed full inference and decision

The frozen incumbent production SHA was `b0446e9bb0607d1c2deb241d4ff7fe2c8b9dc1b9`.
The fresh challenger used the development patch on base
`7346c5af8cacfb3c17517a4dc344221958fc83ab`; this is not a new committed SHA.
The `inference.json` receipt records the exact changed source files and runner
digests. Both arms used source SHA-256
`877c6d39d34ccfb302865ed44f7e08949b0f72be2833f71777066f837e6b8bd6` and
byte-identical proxy SHA-256
`9fa38ce485607e19e0f0069d842aa96774f0509022e410c61085a3acdb44721f`.
The candidate profile SHA-256 was
`e5c0089f4df0bca2f91bcb61d96d3f4ddcd4670085aa4f58f86778c5c7240b5f`.
Identical staged model artifacts, independently frozen annotation/protocol
bytes, and full exact PTS agreement (17,268/17,268) are verified. Full
candidate normal backend completed, 288 durable packets, no degraded stage;
4.91 fps / 58m 33.6s versus 7.36 fps / 39m 04.6s in the archived CPU run.

The [measured matrix](../data-annotations/measured-matrix.md),
[paired CSV](../data-annotations/measured-matrix-iteration2.csv) and
[Word report](../data-annotations/02_Test1_Evaluation_Matrix_Results.docx)
separate the evaluated populations. Review scope decisions:

- **Keep opt-in:** timing 10/6/3 → 12/2/1 TP/FP/FN, F1 69.0% → 88.9%;
  physical 0 → 5 probable true impacts, 0 confirmed, 0 reviewed probable false
  positives; approximate anchors 234/362 → 267/362. Exact reviewed remaining
  false candidates f997 and f1251 and serve miss f831–833 still need evidence.
  A wider guard only shifted the apex to f995, and the terminal-only filter
  could not suppress the floor candidate while the system was still in play.
- **Keep opt-in:** best reviewed rally IoU 44.2% → 84.0%. The one source
  interval f831–1251 remains f891–1260 in candidate output. Thirty-seven of
  38 full candidate rally-end rule checks lack terminal observation and the
  remaining one has a static out censor flag; none yielded a bound winner or
  accepted point. These are rule traces, not 38 adjudicated negatives.
- **Keep uncertainty:** of 12 matched known shot families, one correct,
  three wrong and eight unknown. Full trace: 251/382 strokes lack a
  supported endpoint, 28 lack outgoing speed, and 22 lack hitter court
  geometry; counts overlap. These are evidence-gate counters, not measured
  class error rates. The shadow launch fix is excluded.
- **Keep score semantics:** 38/56 appearance clusters and 33/39 distinct
  visible states versus 34/56 and 32/39; eligible propagated reads
  490/490 versus 241/241. Candidate has one exact representative-frame
  reading, correct; incumbent had none. The reviewed post-rally score did not
  arrive. There is no accepted point and no named identity.
- **No raw quality regression observed on available review:** court valid
  16,941/17,268 both; 4.84 px in the one reviewed court frame; two reviewed
  person boxes unchanged; pose 17/23, raw and selected shuttle 42/44
  (selected metric available only in challenger) within 10 native pixels
  on their respective review samples. No accuracy inferred from freshness.
- **Do not promote:** classification, early rally start, terminal contact
  separation, racket quality and point evidence remain unsolved. Actual CPU
  throughput dropped by about one third. No match-disjoint or GPU/live
  deployment gate passed from this exposed source.

### Local evidence map

Under `~/.local/share/sport-analytics/benchmarks/test1-tuning-iteration2-20261211T164603Z/`:

| Artifact | What it contains |
|---|---|
| `full-challenger/{inference.json,execution.log,events-all.jsonl,events-current.jsonl}` | Tested base and source/profile/runtime hashes, full execution, ledger incl. supersession and retractions. |
| `full-challenger/{annotation-freeze.sha256,metric-protocol.sha256,completed-inference.sha256,post-completion-packets.sha256}` | Original annotation and protocol digests plus inference artifacts and packet hashes. |
| `full-challenger/final-evaluation/{matrix.json,timebase-validation.json}` | Full challenger raw metrics and exact rational clock check. |
| `paired-full/{paired-matrix.csv,paired-matrix.json,paired-failure-trace.json}` | Comparable scores, run receipt digests and reviewed candidate/false-negative trace plus full-video evidence-gate counters. |
| `full-challenger-frame-audit/`, `full-paired-frame-evidence.jpg` | Source-bound screenshots, focus records and paired overlay for frames 939, 945 and 1251. |
| `reference-audit/`, `racket-audit/`, `paired-detector-cadence/`, `launch-smash-shadow/` | Source-only rereview, equipment counterexample, inference cadence isolation and rejected-for-promotion shot experiment. |
| `focused-regression.log`, `full-regression.log`, `git-context-regression.log`, `annotation-regression.log` | 299 focused passes; broad snapshot 4,024 passes and 11 optional fixture skips with one Git-context-only failure in the export, passing when rerun in the unchanged worktree; 14 annotation tests pass. |

Historical receipts, models, jobs, labels and sessions were not replaced.
