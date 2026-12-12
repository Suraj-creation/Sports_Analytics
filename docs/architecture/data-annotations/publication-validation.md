# Test 1 publication verification

## Iteration 2 and dataset archive (2026-12-12)

The progress and evaluation commit
`29e0e7198e58babcaaa4425e7745f33e2f4e6455` contains the implementation,
opt-in profiles and updated evaluation spec, matrix and Word report.
All 102 runtime, runner and profile files pinned for the full candidate run
match the committed bytes. The run receipt retains its original tested
base SHA and exact per-file digests. The default profile and production
model manifest have identical bytes before and after the change.

- The [dataset ZIP](test1-ground-truth-20261210.zip) has 34 entries and an
  internal SHA-256 manifest. It was extracted into an empty directory and
  each archived file passed checksum verification. The
  [archive checksum](test1-ground-truth-20261210.zip.sha256) verifies the
  compressed file itself.
- The reviewed records and supporting tables were compared against the
  frozen annotation run and previously published reference checksums.
  The sole payload adjustment was replacing the local source path with
  the filename in the archive's copy of `dataset/manifest.json`.
  The archive preserves the exact clock for all 17,268 frames.
- Checked 13 reviewed contacts, 47 assessed shuttle frames and 56 reviewed
  score representatives in the extracted tables. The source video, frame
  images, raw intermediate model outputs and caches, runtime data and
  upstream raw CSVs stay in their original distribution locations.
- At publication, 115 focused pipeline and replay tests and 14 annotation
  tests passed. The initial test invocation resolved editable imports
  to the base checkout. The rerun explicitly loaded the task-worktree
  modules. The earlier full offline CPU run and broad regression results
  are recorded in the [iteration 2 spec](../vision-pipeline/test1-tuning-iteration-2.md).

## Original publication (2026-12-10)

The production implementation under comparison was pinned to
`b0446e9bb0607d1c2deb241d4ff7fe2c8b9dc1b9`. Publication adds only
evaluation/annotation tooling, reference review records and documentation.

## Evidence and package checks

- Both Word documents retained their exact original bytes and valid Word
  archive structure. Repository-relative links in the guide indexes resolve.
- All ten portable reference records/attribution files passed SHA-256 checks
  against the staged Git content and a fresh checkout. All source/proxy
  timing and frozen annotation receipts passed the comparison replay.
- Rebuilt the materialized frame evidence, movement proposals, rallies, stroke
  tables, coverage, manifest and pilot metrics from the frozen inputs in an
  isolated run root; all were byte-identical to the original.
- Revalidated the source digest, all 17,268 PTS and JPEG hashes, 39 source
  decoded-frame hash samples and semantic status gates. The validation
  receipt was byte-identical.
- Recomputed the full production evaluation from the retained completed
  production outputs, not a new inference run. All values in the measured
  matrix matched exactly; the CSV and Markdown reports were byte-identical.
- Ruff lint and format checks passed; all 13 independent annotation and
  comparison unit tests passed. Formatting-only prepublication changes
  were checked against the original run's preserved code receipts.

## Existing pipeline regression checks

The broad CPU regression command covered `tests/evaluation`,
`tests/benchmarking`, `engine/tests`, `sports/badminton/tests`,
`agents/tests` and `apps/api/tests` with GPU, network and slow-marked tests
excluded. It reported 3,972 passed, 11 skipped and 15 failures.

The initial 15 failures were specific to the test environment, not changed
production behavior: 13 historical external-reference tests needed the
untracked archived benchmark helper; two command checks reject the substring
`annotat` in any argument, including the checkout directory name
`Data-annotations`. The exact staged tree was exported to a separate neutral
temporary directory and the historical helper copied from the existing
main worktree (verified SHA-256
`2cdc3422f77b7595419f94930eda9c7bb8b989c3920588d8dbab3f57d8494529`).
On that copy, **all 72 tests in both affected existing test modules passed**,
including the 15 initially failing tests. No tracked test or production
code was changed to obtain this result. Across both runs, all 3,987 distinct
executed existing tests passed at least once and 11 were skipped for their
existing optional integration requirements.

Full logs and original code receipts are retained in the private comparison
run and independent reference run. GPU execution is not certified by
these checks; the measured baseline remains CPU-dev. The pilot's limited
review coverage is unchanged.
