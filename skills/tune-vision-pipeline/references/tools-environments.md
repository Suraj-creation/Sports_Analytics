# Choose tools and execution environments

**Inputs.** Project restrictions, task, tools actually available, in-scope data and deployment profile. Record chosen tool, observed capability/version, access, reason and fallback. Prefer a supported project command, connector or local file inspection when it can perform the task.

| Need | Decision |
| --- | --- |
| Inspect code and sources | Use repo search, Git and read-only connectors. Use primary docs, papers and pinned source for research. A browser is useful for interaction, rendering, and sources that cannot be inspected through a suitable API. |
| Inspect annotated output | Use canonical-frame evidence and existing UI or data viewers. FiftyOne helps with frame review or duplicate candidates when available. TrackEval suits reviewed tracking associations, and TIDE suits box/mask error decomposition. Validate scorer scope before drawing application conclusions. |
| Evaluate and search | Use the approved deterministic scorer and current runner. Start with the seeded incumbent comparison. Use Optuna for justified conditional numerical search. Keep authoritative run artifacts in the project store; use an existing MLflow integration for optional search/indexing. |
| Profile and verify | Compare lean workload on the target runtime. Use Nsight or backend profiling for the bottleneck in scope. Use TensorRT tooling for a compatible engine and CUDA environment. Use Playwright, host browser tools or native automation for the application path only when available and authorized. |
| Observe agents and pipelines | Use host task events for coordination, project artifacts for engineering history and installed telemetry for performance. Add OpenTelemetry when cross-process timing matters and infrastructure exists. Keep domain decision lineage and sealed evidence separate from sampled telemetry. |

## Authorized local/GPU handoff

Keep one local integration writer and one designated compute checkout. The branch coordinates the work. The full commit, canonical skill export digest, artifact/data versions and runtime profile identify the job. Finish local edits; commit and push only if allowed for the intended operation. At authorized preflight resolve the configured SSH alias. Require strict host-key checking, noninteractive least-privilege key authentication and agent forwarding disabled. Use the selected route and never silently switch to a public endpoint. Keep credentials, resolved host details, private keys and holdout paths out of instructions, manifests and logs.

Fetch the approved branch into the clean compute checkout. Confirm the approved repository and that the exact commit is reachable from the fetched ref before running it in detached mode. Reject a dirty or mismatched checkout and preserve existing local and remote edits. Use the existing sanctioned runner and declarative, validated job parameters. Record model/engine hashes, actual backend/device and runtime, inputs, working directory, expected outputs and resource limits. Confirm key-based access and trust through host configuration. Separate the compute-only worker from the evaluator's sealed storage.

Publish run receipts and status independently of the connection. On disconnect or worker loss, reconcile the existing job ID, attempt lease and hashes before retrying. Collect only allowlisted relative artifact paths, rejecting traversal and symlink escapes. Verify artifact size, digest and destination scope. Report server timing as server-only unless it is the actual deployment profile. For each authorized installation, stage the same reviewed skill export in the host's configured discovery mechanism, compare the canonical digest, then activate and verify discovery before stating parity. If access, host capability or the required environment is absent, complete local authorized inspection and state the verification gap.

**Output.** Observed capability, supported alternative or blocker, exact authorized runtime and source identities, and verifiable results or remaining checks. Tool discovery alone neither establishes permission nor proves that a target run succeeded.
