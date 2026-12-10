# Implement an authorized candidate

**Inputs.** Reviewed proposal, pinned base and specs, exact file boundaries, dependency/artifact rights and authorized tools.

1. Use the project’s ordinary entry points and existing interfaces. Preserve prior behavior and format support except where the approved proposal changes them. Keep evidence on the actual path, especially explicit uncertainty, unknown outputs, fallbacks and state resets. Maintain compatible schema handling and invalidate only affected caches.
2. Introduce the smallest experimentable change. Pin third-party code and weight artifacts after verifying terms and provenance. Use a trusted loader and isolated, least-privilege execution for unfamiliar components. Validate geometry, timebase, tensor preprocessing/output semantics, actual backend placement and resource claims as separate assertions.
3. Check the normal invocation path with existing tests or fixtures when authorized, including old data, reset/retry and position/identity edge cases. When media/GPU work is authorized, use the approved execution profile and collect bound output for a paired comparison. Confirm the application displays the evidence and preserves uncertainty with an approved UI verification path where relevant. Label all unrun checks accurately.
4. Preserve baseline artifacts and original review data. Limit writes to assigned files, coordinate shared schema changes with the lead, and send a checkpoint when a spec or assumption changes. Recheck authority before commits, pushes, external writes and production action.

**Output.** Candidate diff/config, source and artifact identities, results and limitations, files and specs affected, known regressions and rollback instructions. Hand off to independent verification. Record absent execution or approvals instead of inferring runtime success from static code.
