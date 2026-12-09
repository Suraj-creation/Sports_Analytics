# Main publication gate — 9 December 2026

Scope: integrate the verified court ownership/source-provenance change,
published vision pin `dd1f8d7722d66df5fba31344079612e6833bf8a4`, onto
main base `7446b9093b92887ece33bd74bc21f5860dedd025`. Downstream shuttle
mask and association findings are diagnostic only; no experimental
profile, model, threshold, identity/contact/score behavior was promoted.

## Broad regression and repairs

The original full backend test attempt exposed nine failures in
partial-segment progress tests: a dynamic legacy adapter could synthesize
`seed_from_source` through `__getattr__`, causing the optional source port
to be selected even for a pixels-only plugin. A new explicit legacy-proxy
regression failed on the published candidate. The runner now requires a
statically declared optional port and a callable bound implementation,
retaining legacy pixel-only seeding otherwise. Explicit source-aware
plugins still receive source samples. The runner remains sport-neutral.
The focused legacy/provenance/independent-plugin/sequential tests passed
(26). The exact original three recordings were rechecked through the
production dispatcher without changing the source sampler, raw fits,
calibration or canonical playback. BGR resize's uint8 type is explicitly
annotated with a cast that does not modify the image bytes.

A stale synthetic four-person browser fixture also failed on the unchanged
main base at the same observed-pair-coverage assertion. The fixture did
not declare observed detection or matching camera/player context, which
are mandatory by the existing analytics evidence contract. The disposable
test server now supplies both in its controlled synthetic fixture; no
production evidence gate or browser assertion was relaxed.

The first evaluation attempt placed its temporary outputs inside the
source checkout and lacked an existing hash-pinned archived metric helper.
The harness correctly rejected those conditions. The repeated run used
external temporary storage and an isolated copy of the exact existing
helper (SHA-256 `2cdc3422f77b7595419f94930eda9c7bb8b989c3920588d8dbab3f57d8494529`).
No evaluator logic or matching criteria changed. The first browser attempt
lacked the installed Playwright version's matching headless shell; it was
installed in the isolated test artifact directory, not shared runtime.

## Verification results

| Gate | Result |
| --- | --- |
| Full backend CPU suite (engine, badminton, agents, API) | 3,188 passed, 1 optional fixture skipped, 20 pre-existing/tool warnings |
| Explicit retained source-bound scene fixture | 1 passed separately (the optional backend skip) |
| Benchmark/evaluation tests | 799 passed, 10 skipped (explicit source-bound completed-NN fixture not available for this producer pin) |
| Frontend Vitest | 264 passed, 52 files |
| Frontend production build | TypeScript + Vite passed |
| Real isolated browser/API/embedded engine | 8/8 passed, including upload, seek/playback, four-person review, score correction and reload, export |
| Scoped Ruff | Passed |
| Scoped strict mypy | 34 existing diagnostics on original main, exactly the same 34 on final candidate; no added diagnostics |
| Fresh court dispatcher replay | 72 source sample/fit records and 192 canonical frame/geometry records exactly match the published verified candidate |

Full backend regression was run following the behavioral optional-port
repair. The only subsequent runner edit was the type-only cast for the
BGR uint8 contract; the final scoped tests, static comparison and exact
source/canonical replay cover this edit. The browser fixture fix is
test-only and all eight browser scenarios were executed with it.
No production application data, serving process, profile or model assets
were mutated during validation. The browser tests used a disposable
embedded API on a separate port and a throwaway model-free synthetic clip.

**Limitation:** actual CUDA arithmetic still fails on both GPUs (loaded
580.178.04 against installed 580.196.07; error 804). The merged court
implementation runs on CPU and the reference GPU profiles/models remain
unchanged. This gate provides CPU, controlled integration and real-video
court evidence, not a CUDA neural performance/quality claim. GPU validation
and held-out downstream label review stay pending.

Local evidence under the dedicated task worktree:
`artifacts/benchmarking/main-integration-vision-20261209T165724Z/`.
Preserved original failures, retry and final logs, JUnit XML, browser traces,
baseline fixture reproduction, source hash, static comparisons, real-video
parity and publication receipt. No generated evidence, model assets or
local credentials are included in Git.
