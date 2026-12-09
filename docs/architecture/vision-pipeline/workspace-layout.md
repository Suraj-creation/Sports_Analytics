# GPU workspace artifact layout (9 December 2026)

The workspace has two Git worktrees, `Sports_Analytics` (production/main)
and `vision-pipeline` (isolated continuation). The existing small shared
`../gpu-env.sh` and `../start-server.sh` are runtime dependencies and are
retained at their established paths. Do not reinstall the shared runtime or
touch production data, sessions, model cache, or unrelated jobs.

Historical audit/evaluation directories were consolidated into ignored
local artifact directories instead of discarding source-bound evidence.
The original run names and internal relative file names remain unchanged.

| Former workspace-root directory | New location, relative to workspace root |
| --- | --- |
| `vision-pipeline-court-20261209` | `vision-pipeline/artifacts/benchmarking/vision-pipeline-court-20261209` |
| `vision-pipeline-evidence-20261209` | `vision-pipeline/artifacts/benchmarking/vision-pipeline-evidence-20261209` |
| `comprehensive-audit-runs-20261110` | `Sports_Analytics/artifacts/benchmarking/root-history/comprehensive-audit-runs-20261110` |
| `disk-audit-20261105` | `Sports_Analytics/artifacts/benchmarking/root-history/disk-audit-20261105` |
| `disk-audit-rescan-20261105` | `Sports_Analytics/artifacts/benchmarking/root-history/disk-audit-rescan-20261105` |
| `ground-truth-validation-artifacts-20261110` | `Sports_Analytics/artifacts/benchmarking/root-history/ground-truth-validation-artifacts-20261110` |
| `ground-truth-validation-artifacts-20261111` | `Sports_Analytics/artifacts/benchmarking/root-history/ground-truth-validation-artifacts-20261111` |
| `ground-truth-validation-artifacts-20261112` | `Sports_Analytics/artifacts/benchmarking/root-history/ground-truth-validation-artifacts-20261112` |
| `sequential-benchmark-20261106` | `Sports_Analytics/artifacts/benchmarking/root-history/sequential-benchmark-20261106` |
| `main-release-validation-20261120` | `Sports_Analytics/artifacts/benchmarking/root-history/main-release-validation-20261120` |

See the local archive inventory `root-relocation-20261209.json` under
`Sports_Analytics/artifacts/benchmarking/root-history/`. It records
original/new paths, same-directory inode and entry counts, and the retargeted
archive symlinks. Historical source snapshots, reports, receipts and
SHA lists keep their original execution-time path references, by design.
Resolve any old absolute paths via this table; do not rewrite frozen evidence.
When rerunning an old harness, adapt path references in a fresh copy and
keep its source hash. In particular the relocated court harness is
`visual-relocated.py` next to the original `visual.py`, and a relocated
comparator template is `compare-relocated.py`. Bind new output directories,
not prior receipts. The December published verification scripts using
`Path(__file__).resolve().parent` resolve their moved run root automatically.

## Root cleanup results

Historical audit/evaluation folders are not additional Git worktrees.
The inactive contents of `single-video-validation-20261113` are now under
`Sports_Analytics/artifacts/benchmarking/root-history/single-video-validation-20261113/`.
The original `single-video-validation-20261113/run06` remains in place:
the deliberately retained isolated API on port 8011 (PID 1159298) holds
its SQLite/log files open. Production on port 8010 is separate. Both health
endpoints passed after relocation. Retire the isolated API only with owner
approval; then archive that final run and remove the empty root folder.

95 historical and 8 inactive single-video exact duplicate files were
deduplicated by full SHA-256, mode/owner/size and same-filesystem hardlinks
within the local historical archive only: 9,376,956,416 allocated bytes
(~8.73 GiB) recovered. Paths and content retained; original file-specific
timestamps/inodes recorded. Keep the historical archive immutable and copy
out before future modifications. No production source, data, model files or
current vision evidence were linked into those historical duplicates.

The original December artifact SHA manifest was rechecked after relocation
and every listed file matched. Current production Git worktree remains
clean, and the task worktree contains documentation updates only.
