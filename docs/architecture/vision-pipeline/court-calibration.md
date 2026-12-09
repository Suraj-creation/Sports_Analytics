# Court calibration and camera geometry

**ID** `badminton.court-calibration` · **Revision** 1 · **Implementation**
`court_lines_v1`, OpenCV/NumPy on CPU · **Scope** singles, doubles and unknown,
including fixed multi-court and moving broadcast cameras.

## Inputs, stages and outputs

- `SessionRunner` samples 24 evenly spaced source seeks at midpoint offsets.
  It chooses the validated video stream, takes the first eligible decoded
  frame, applies source rotation and resizes to analysis dimensions as BGR
  uint8. Source PTS are in the source clock. These images also warm the shuttle
  background. Ordered analysis later consumes the canonical proxy.
- `BadmintonSession.seed` restores an existing calibration when compatible.
  Otherwise `_auto_calibrate` runs `detect_court` across the source sample
  batch. `court_lines.py` uses white-line extraction, an optional mat-colour
  gate, line families, planar hypotheses, support scoring and ICP refinement.
  `choose_main` groups valid fits by camera residual, ranks groups by sample
  count and total line support, then uses the strongest-support fit of the
  winning group. A broad shared mat is insufficient evidence for a court.
- The calibration event stores the court-to-analysis-image homography, line
  count, pixel RMS, support/precision, camera pose estimate, sample coverage,
  fixed-camera decision, reference and validity. Court coordinates are in
  metres on the floor. Both formats use the painted court template for
  calibration. Domain rules later select the correct playable dimensions.
- `BadmintonPerception._scene`, `CourtTracker` and `CalibrationLifecycle`
  use per-frame fits, background continuity and cut signals to classify the
  view and decide whether geometry may admit observations. Fixed-camera
  reacquisition verifies the selected geometry rather than searching for a
  neighbouring court. Lost, alternate and held evidence has different
  authority. Calibration changes reset dependent state and the plugin's
  perception cache checks calibration/isolation identity.

## Effective controls

| Binding | Default and effect |
| --- | --- |
| `SessionRunner._sample_keyframes` | 24 source seeks, independent of detector cadence |
| `court_lines.detect_court` / `CourtTracker` | 960px search width and 640px tracking width |
| `MIN_PRECISION`, `MIN_SUPPORT`, `MIN_LINES`, `MIN_AREA` | 0.60 painted precision, 0.90 frame-widths of support, 2 lines in each family, 4% visible area |
| `MAX_DENSITY`, `TOP_LINES`, `PRE_KEEP`, `REFINE_TOP` | 0.20 line-pixel density, 7 lines per family, 600 pre-ranked hypotheses and 8 refinement candidates |
| `SAME_HEAD_TOL`, `TRACK_CONTINUITY` | 0.20 head residual and 0.10 consecutive-motion residual |
| `CourtTracker` | Search every 4 lost frames before backoff, verify still view every 8, hold up to 3 frames, reject short fit runs within each returned chunk |
| `is_fixed_camera` | At least four samples and at least 85% stable background comparisons; uses background motion rather than court-fit identity |
| `CameraTracker` | Background-camera verification defaults to every 4 frames and realignment every 6. |
| `Profile.court_verify_every_s` | Declared but unused in the current host/plugin implementation. |

The numerical fit scores are heuristics. Painted lines can be occluded,
blurred, ambiguous between courts or distorted by the lens. A floor homography
does not measure airborne depth, establish a shuttle's court, or prove contact
or an official line call. For unverified court geometry the component degrades
and the user can supply named landmarks. Later per-frame admission has its own
evidence and can abstain independently of bootstrap success.

## First diagnosis and comparison

**COURT-001**. The incumbent normal runner discards source position when
handing warm-start images to the sport. Its selected automatic fit may have
`ref_frame: null` with no source observation identifier, so a reviewer cannot
reliably recover the fit's actual source image from the event. Filling
`ref_frame` with a source seek ordinal would incorrectly identify a canonical
proxy frame.

The bounded change carries optional source observations through the existing
seed boundary and records the selected stream, decoded PTS, time base and image
digest in the calibration event. Existing geometry, selected frame, confidence,
manual and canonical re-detection, and per-frame inference are reference
behaviors. Pixels-only sport plugins retain their existing warm-start contract.

The paired development comparison uses the repository's recorded stationary
multi-court case, low-angle doubles and broadcast singles. Hash each source,
run both arms from fresh event stores, compare all sampled image hashes and
selected homographies, then verify the candidate's reference record against
the selected image. Review the sample sheets and selected projected court.
Report missing frames, unverified fits and visibly misaligned geometry without
altering reference labels. A mismatch in selected geometry disconfirms
provenance-only parity.

Historical evidence is in the [multi-court incident](../../multi-court-isolation.md)
and the [low-angle doubles diagnosis](../../testing/feedback-20261030-detection-score.md).
The documented roof-beam false fit was already addressed by the surface mask.
Cross-chunk short-fit suppression is a separate static finding and needs
reproduction before changing geometry authority.

## Validation record, 9 December 2026

Run `vision-pipeline-evidence-20261209` used the same `codex/vision-pipeline`
checkout on both hosts. The source patch tested against base `7446b90` had
SHA-256 `eff20b5cbb3039128d0dfb659d5c02ba3287b0ac01b783ee6b004bf5efc368ba`.
Each arm used a fresh event store, the application's source warm-start sampler
and OpenCV 5.0.0 on CPU. Both new regression checks failed on the incumbent.
The patched runner passed all 41 focused engine, plugin, court-isolation and
camera tests. Ruff and the scoped Git diff check passed.

| Development recording | Fits in both arms | Selected seek | Source PTS | Time base |
| --- | ---: | ---: | ---: | --- |
| Stationary multi-court | 18 / 24 | 0 | 5717287238 | 1 / 90000 |
| Low-angle doubles | 17 / 24 | 0 | 205056 | 1 / 15360 |
| Broadcast singles | 19 / 24 | 10 | 2704896 | 1 / 12800 |

The 72 source image hashes, fit records, selected homographies, existing event
fields and six rendered overlays matched across arms. Each new
`source_reference` included the actual stream index, PTS and rational time base,
the media hash and the resized BGR image hash. `ref_frame` remained null for
these source-derived fits. PTS can start at a nonzero source position, and the
seek index counts requests rather than decoded source or proxy frames.

Visual review found that the selected fixed-camera reference followed the
right-hand court, the low-angle doubles reference followed floor markings
under the net, and the singles reference followed the painted broadcast court.
Multi-court samples 6 and 15 had candidates spanning courts. Samples 18, 19
and 22 fitted the neighbouring left court. Several singles close-ups gave
no verified fit. These examples show why the raw fit fraction measures
candidate availability and cannot serve as target-court accuracy. A geometry
change needs owned-court annotations or an agreed review protocol, with these
frames and the successful selected references retained as counterexamples.

The media boundary normalizes PyAV's numerator and denominator to a Python
`Fraction`. Follow-up patch SHA-256 `5302e9cf898c235bb3d724360b443c8425569b59441a57984c995cd3b8d8a5e3`
passed the same 41 tests and reproduced all paired geometry and overlay
results. Independent seeks to each published source timestamp reproduced the
three exact BGR hashes. The final receipts are `comparison-normalized.json`
and `source-reference-replay.json`.

`comparison.json`, the per-arm receipts, overlays and logs are stored in the
isolated run directory under the GPU worktree's ignored artifact archive. The CUDA smoke check could not
initialize: the loaded NVIDIA kernel module was 580.178.04 and installed NVML
was from 580.196. No CUDA inference performance or downstream model accuracy
was measured by this first-component run.

## Court ownership and agreement

**COURT-002**, fixed-camera ownership policy v2. The exposed stationary
multi-court recording had nine of 18 valid raw proposals outside the selected
reference's image-space tolerance. Some proposals fitted the adjacent court
and others spanned more than one court. The existing locked-court refit could
verify the intended court on all 24 seed images. A flat camera or line-fit
coverage count cannot establish ownership of a particular court.

Fixed-camera bootstrap groups raw hypotheses only when their visible court
lines agree in both directions, within 2% of image width and allowing the
court's 180° symmetry. Indistinguishable images contribute one vote. A court
needs repeat support and an uncontested strongest group. The shared
`verify_locked_court` path then checks the selected court against every
sample, using the reference's visible lines as the guard against substituting
an adjacent court. The lock requires confirmation in at least two distinct
images. A fixed camera without this evidence publishes no new automatic
calibration. The named-landmark workflow remains available for ambiguous
court ownership.

`coverage` remains the raw fit fraction. `selected_court_coverage` and
`selected_court_samples` describe selected-context support across returned
seed images. The sample indices are zero-based positions in the returned seed
batch. `selected_court_evidence` identifies `locked_court_refit` for fixed
installations and `camera_head_agreement` for broadcasts. The broadcast
policy uses the existing camera-head residual and continues to allow pans,
zooms and separate camera views. Camera-head agreement alone provides weaker
evidence than a fixed-court refit.

The new policy executes for fresh automatic calibration. Existing event
records restore their saved geometry, and manually selected courts retain
ownership. Fixed-camera court cache identity includes the verifier version.
Historical artefacts remain available with their recorded producer identity.

## Published-candidate verification — 9 December 2026

Tested pin: `dd1f8d7722d66df5fba31344079612e6833bf8a4` on the existing
`codex/vision-pipeline` GPU task worktree, fast-forwarded from `7446b90`.
The transferred source was the intermediate ownership version. The exact
published ref and ancestry were verified; scoped binary diffs, untracked
specifications and the retained stash
`9315924515148c2e55fac92f5665803321933b20` preserve the old working copies.
No independent changes were identified. The earlier final worker had status
1, an empty log and no final receipt; the intermediate comparator had
compared the intentionally changed reference-selection bit as raw detector
lineage. No earlier files were overwritten.

**Runtime:** the host boot is still 2026-10-05 06:34:14 IST; kernel
`6.8.0-138-generic`, loaded NVIDIA 580.178.04, on-disk module 580.196.07,
NVML library 580.196. Both real CUDA arithmetic attempts (sum of squares
0–15, expected 1240) failed at initialization, error 804; no arithmetic
completed. Python 3.12.12, PyTorch 2.14.1+cu126, OpenCV 5.0.0. Do not
restart the production application or modify shared drivers/installed packages
outside an owner-authorized maintenance window. The following court-only
checks use CPU, not a CUDA performance or model-quality run.

**Focused regressions:** 72 passed in 65.41 seconds (court lines, isolation,
locked visibility, plugin court/camera, engine stream selection and independent
pipeline plugin). Fresh isolated stores, default `court-component-cpu`
profile (neural models disabled), same source/proxy bytes, 24 source samples
and a 64-frame canonical window per recording. Exact raw hypotheses and
resized BGR image SHA-256s match all 72 incumbent samples; only the selected
reference flag may change. All 192 canonical (frame index, BGR SHA-256) pairs
match. An independent timestamp seek reproduced each of the three candidate
source-reference BGR digests. All keep `ref_frame: null`.

| Recording | Raw fits (both) | Selected-context support (candidate) | Withheld sample indices | Reference seek before → after | Canonical valid-main before → after |
| --- | ---: | ---: | --- | --- | ---: |
| Stationary multi-court | 18/24 | 24/24 locked refits | none | 0 → 2 | 62/64 → 62/64 (896–959) |
| Low-angle doubles | 17/24 | 16/24 head agreement | 1, 5, 6, 10, 11, 13, 17, 23 | 0 → 0 | 54/64 → 54/64 (4200–4263) |
| Broadcast singles | 19/24 | 18/24 head agreement | 1, 5, 11, 15, 18, 23 | 10 → 10 | 62/64 → 62/64 (1500–1563) |

Multi-court source overlays: raw samples 4, 6 and 15 span courts; 10 is
shifted; 18, 19, 20 and 22 select the neighboring left court. These eight
raw proposals fail the selected reference proximity gate and are replaced
by verified right-court geometry. Nine failed proximity to the *incumbent*
reference (also sample 23, a marginal right-court fit now inside the selected
reference tolerance). The independent replay calls `verify_locked_court` on each source sample:
24/24 distinct sample replays verify. That verifier measures a refit and
then deliberately returns the frozen reference H on success. An additional
replay records the measured `refine_court` H before locking, with all 24
fits passing the proximity gate, and paired overlays for the implicated
images. Both measured and locked geometries follow the painted right court
in the reviewed examples. Six samples with no raw fit recover via the
locked verifier.

Doubles sample 11 is misaligned over the audience; singles sample 11 is a
different close camera. Both are valid raw fit proposals but not selected
head evidence, and are withheld. Main-view reference H and all canonical
geometry/state rows remain exactly unchanged on the two broadcast/nonfixed
cases. Source sheet labels say "verified court" for selected head agreement;
this is weaker than a locked geometric refit, not independently verified
ownership. Canonical overlays inspected side by side at offsets 0, 16, 32,
63; right court remains selected in multi-court, normal floor line coverage
remains in singles/doubles. Geometry/state counts are unchanged per frame:
two REACQUIRING in each window and eight additional alt/LOST in doubles.
Those abstentions are preserved; no extra valid views manufactured.

**Verdict:** passes the published slice's explicit development checks;
not a held-out accuracy or full-match ownership claim. We did not assign
player identities, measure shuttle depth, infer contacts or score points.
The raw fit fractions and selected-context coverage have different
denominators/authority. Diagnostic visual judgement is separate from
independently reviewed labels. Further tests need other courts with
owner-specified targets and independently reviewed difficult negatives.

Artifacts (under `artifacts/benchmarking/vision-pipeline-court-20261209/published-dd1f8d7-20261209T135523Z/`):
`tested-sha.txt`, `reconciliation/`, `gpu-check.log`,
`focused-tests.log`, `visual.log`, `input-hashes.txt`,
`candidate/receipt.json` and per-case `samples.jpg`, `selected.jpg`,
`canonical.jpg`; `comparison-published.py` and
`comparison-published.json`; `source-reference-replay.json`;
`locked-refit-replay/receipt.json` and `sample-XX.jpg`;
`locked-measured-refit-replay/receipt.json` and `sample-XX.jpg` record both
measured and locked H. Frozen incumbent
is the sibling `incumbent/` with its receipt and overlays; raw historical
diagnosis is the sibling `diagnosis/`. New scripts and artefacts remain
outside Git. The comparison explicitly checks the raw fields excluding the
selection flag, then independently checks selected H, source linkage and
playback state. No threshold or model was changed to pass the comparison.

Next dependency: [shuttle observation](shuttle-observation.md).
