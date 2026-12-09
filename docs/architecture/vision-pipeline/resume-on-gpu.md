# Resume the vision pipeline on the GPU server

Use this as the next agent's work brief. The owner requested continuation on
the GPU server itself. Use the existing Windows and GPU worktrees and the
branch `codex/vision-pipeline`. The GPU task worktree is
`~/Desktop/sport-analytics/vision-pipeline`. The original common base is
`7446b9093b92887ece33bd74bc21f5860dedd025`. Fetch the published
`origin/codex/vision-pipeline` and compare its full SHA with the owner's
handoff message. Use that commit as the candidate pin for this round.

## Objective and scope

Finish the first component, badminton court calibration and camera geometry,
then advance one measured component at a time. Read `AGENTS.md`, `CODEX.md`,
`CLAUDE.md`, [pipeline map](README.md), [component spec](court-calibration.md)
and the Tune Vision Pipeline skill. Check the application's real entry point
before debugging. Keep the generic runner in `engine/` sport-neutral and
court geometry and evidence decisions in `sports/badminton/`. Use existing
component and plugin contracts for future replacement. Maintain singles,
four-player doubles, unknown format, moving broadcasts and fixed multi-court
installations as explicit cases.

Each component spec should record source and canonical timebases, coordinate
conventions, typed inputs and outputs, actual model and artifact identities,
effective configuration and knobs, selection and abstention gates, state
reset/restore, cache identity, failure evidence, verified limitations and the
next falsifiable experiment. Preserve reviewed labels and accepted baselines.
Keep observed, tracked and derived evidence distinct. No generated video,
model weights, credentials or raw evaluation data belong in Git.

## Reconcile the worktree before running anything

The GPU worktree may contain previously transferred uncommitted copies of the
changes now published on the branch. The last remote worker may also have run
after SSH disconnected. Start with `git worktree list`, `git status --short
--branch`, `git diff --stat`, `git diff --cached --stat`, and the full
`git rev-parse HEAD`. Inspect untracked paths. Fetch only the task branch
and verify its tip and ancestry before updating the working tree.

```bash
cd ~/Desktop/sport-analytics/vision-pipeline
git branch --show-current
git status --short --branch
git fetch origin refs/heads/codex/vision-pipeline:refs/remotes/origin/codex/vision-pipeline
git rev-parse HEAD refs/remotes/origin/codex/vision-pipeline
git merge-base --is-ancestor HEAD refs/remotes/origin/codex/vision-pipeline
```

If the tree is dirty, compare every path against the published commit and the
stored patch receipts. Back up the tracked binary diff and any task-owned
untracked spec files outside Git. Once identified, preserve just those scoped
working copies with a path-limited stash (include the verified untracked docs
if present). Leave any unknown or unrelated work in place. Fast-forward with
`git merge --ff-only refs/remotes/origin/codex/vision-pipeline` when safe,
check the full SHA, and retain the backup until all scoped changes have been
reconciled. Avoid reset, clean and force-push. Keep the existing task worktree.
The adjacent `Sports_Analytics` checkout provides the installed environment,
read-only inputs and model assets. Preserve its production service and data.

## Restore and prove CUDA

The last confirmed bad state had loaded module **580.178.04** and installed
NVIDIA userspace and on-disk kernel modules **580.196.07**, with both DKMS
builds present. NVML reported a driver/library mismatch and PyTorch failed at
CUDA initialization. An active application held both NVIDIA devices.
Noninteractive sudo required a password. The owner said they would reboot
from an admin session, and SSH subsequently timed out. The post-reboot state
was unverified at publication.

At the GPU console or via the approved private connection, record boot time,
`uname -r`, `/proc/driver/nvidia/version`, `modinfo -F version nvidia`,
and `nvidia-smi --query-gpu=index,name,driver_version --format=csv`.
If they still disagree, check the current boot and selected on-disk module.
A stale module in the boot image is a separate diagnosis if a confirmed
restart still loads the old version. Use the owner's maintenance window and
admin access for driver or boot-image repair. Preserve unrelated jobs and
do not stop the app or replace shared packages during a routine check.

```bash
source ../gpu-env.sh
GPU_PY="$PWD/../Sports_Analytics/.venv/bin/python"
"$GPU_PY" - <<'PY'
import torch

assert torch.cuda.device_count() == 2
for index in range(2):
    device = torch.device("cuda", index)
    x = torch.arange(16, device=device, dtype=torch.float32)
    value = (x * x).sum().item()
    torch.cuda.synchronize(device)
    assert x.is_cuda and value == 1240
    print(index, torch.cuda.get_device_name(index), torch.cuda.get_device_capability(index), value)
PY
```

Keep a receipt with the loaded driver, actual device names, PyTorch and CUDA
runtime versions, and both completed calculations. OpenCV court fitting runs
on CPU on this same server. Record its backend separately from the CUDA check.

## Verify the published court candidate

- Source provenance is implemented in the existing warm-start path. The
  generic sampler carries the decoded source PTS and normalized rational
  time base. The badminton event publishes the media hash and resized BGR
  digest. `ref_frame` stays reserved for canonical proxy indices. Other
  sport plugins retain their pixel-only seed contract.
- The stationary candidate requires repeated image-space agreement in both
  directions, ignores identical samples when voting, abstains on tied courts,
  and re-verifies the selected geometry with the same locked verifier used
  for playback. It needs at least two distinct image confirmations. Moving
  broadcasts retain camera-head selection, distinguish camera agreement from
  fixed geometry confirmation, and use separate raw fit counts. Existing
  manual ownership and saved calibrations keep their recorded geometry.
- Source-provenance work already passed 41 focused checks. Independent
  source-timestamp seeks reproduced all three selected image digests.
  The first court-ownership candidate passed 56 focused checks. Its
  real-footage log showed 24 target-supported multi-court samples and
  16 selected-head support samples for the low-angle doubles recording.
  The final added distinct-image and cropped-edge guards were sent to the
  GPU worktree. SSH disconnected before their full test and visual verdict
  could be read. Treat that final verdict as pending until verified.

Read existing receipts first and reconcile them against the exact source.
These experiment folders were originally siblings of the GPU task worktree.
They are now stored under its ignored `artifacts/benchmarking/` archive.
Original receipts retain their execution-time paths; see [workspace layout](workspace-layout.md).

| Artifact | Purpose |
| --- | --- |
| `artifacts/benchmarking/vision-pipeline-evidence-20261209/comparison-normalized.json` and `source-reference-replay.json` | Provenance-only paired result and exact source PTS reproduction |
| `artifacts/benchmarking/vision-pipeline-court-20261209/diagnosis/receipt.json` | Incumbent raw fit, anchor match, locked refit and camera residual data |
| `artifacts/benchmarking/vision-pipeline-court-20261209/incumbent/receipt.json` | Pinned source/proxy bytes and canonical-window baseline |
| `artifacts/benchmarking/vision-pipeline-court-20261209/worker.status`, `green.log`, `court-consensus/` | Intermediate ownership experiment |
| `artifacts/benchmarking/vision-pipeline-court-20261209/final.status`, `green-final.log`, `ownership-final/`, `comparison-final.json` | Latest worker receipt, tests and final paired results if the job reached completion |
| `artifacts/benchmarking/vision-pipeline-court-20261209/visual.py` and `compare-final.py` | Source-bound diagnostic render and comparison harness |

The archived `worker.sh` and `final.sh` were patch-transfer jobs pinned to
the old working state. Read their logs, but run the diagnostic Python entry
point directly after checking out the published commit. If the final run is
incomplete, choose a fresh output directory, retain the old receipts and
record the full commit, profile, Python/OpenCV versions and SHA-256s of the
harness, source media and canonical proxy. Reuse the frozen incumbent and
comparison rules. Run the focused suite from the dedicated task worktree.

```bash
source ../gpu-env.sh
GPU_PY="$PWD/../Sports_Analytics/.venv/bin/python"
export PYTHONPATH="$PWD/engine/src:$PWD/sports/badminton/src:$PWD/agents/src:$PWD/apps/api/src:$PWD"
"$GPU_PY" -m pytest -q \
  sports/badminton/tests/test_court_lines.py \
  sports/badminton/tests/test_court_isolation.py \
  sports/badminton/tests/test_locked_court_visibility.py \
  sports/badminton/tests/test_plugin_court_lines.py \
  sports/badminton/tests/test_plugin_camera.py \
  engine/tests/test_media_stream_selection.py \
  engine/tests/test_independent_pipeline_plugin.py

run=artifacts/benchmarking/vision-pipeline-court-20261209
output="$run/published-$(git rev-parse --short HEAD)-$(date -u +%Y%m%dT%H%M%SZ)"
CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  "$GPU_PY" "$run/visual-relocated.py" "$output"
```

For a fresh run, copy the comparator into the experiment directory and bind
its candidate input and JSON output to the new path. Validate source and proxy
digests, all 72 sample image hashes, raw candidate lineage, and the 192
canonical playback frames. Review the saved overlays side by side. Use the
stationary multi-court window 896–959, low-angle doubles 4200–4263 and broadcast
singles 1500–1563. Inspect source samples 6 and 15 for cross-court spans and
18, 19 and 22 for the neighbouring left court. The selected right court
should be independently confirmed or withheld. Check doubles sample 11 and
singles sample 11 keep distinct camera evidence. Protect existing main-view
coverage and known correct court projections. A 24/24 verified sample result
on this development recording describes the loaded footage and does not
establish held-out accuracy.

Close this slice with the driver/kernel proof, tested SHA, focused test
count, paired results with denominators and abstentions, and the visual
artifact paths. Keep the work isolated from production. Once ownership and
view gating are verified, use the same method on the next downstream
boundary. Trace the first real error through shuttle and player detection,
then tracking/identity, contact/shot, rally and scoring in dependency order.
Work one failure cluster at a time. Keep explicit unresolved identities,
events and winners wherever evidence falls short, and never promote
diagnostic labels or model observations to reviewed truth.
