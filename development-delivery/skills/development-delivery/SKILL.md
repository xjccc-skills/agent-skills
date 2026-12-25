---
name: development-delivery
description: Use for implementations, fixes, refactors, readiness reviews, releases, and live incidents. Define observable acceptance, choose evidence for the task, and require Development Delivery plus Clean Code Review before completing changes.
---

# Development Delivery

Establish goal, deliverable, observable acceptance, verification, and architecture,
compatibility and authorization boundaries from the request and project evidence.
Ask only about material gaps; continue independent work and retain valid results
when feedback changes the task. Reproduce a bug before fixing it; distinguish
observations, hypotheses and missing evidence.

## Select the current route

- **Plan or review:** read-only except for requested artifacts. Identify evidence
  and gaps; do not perform the proposed change.
- **Local change or preview:** make the smallest effective change; rerun its actual
  entry point with representative and relevant failure/boundary cases. Check
  preserved behavior and side effects. Stop at the requested result, not an invented CI, PR or release.
- **Readiness:** stay read-only except for explicitly requested artifacts. Check
  the exact candidate, target, diff, applicable tests and policy gates. Distinguish
  passed, failed, skipped, pending and inaccessible checks. Reassess after changes.
  Pre-publish evidence need not include a published artifact.
- **Release:** verify target, artifact, version, consumer compatibility and
  recovery before risky writes; after an authorized release, verify the actual
  distribution/serving path with a clean consumer or equivalent. Build, tag,
  merge and upload are not proof of availability.
- **Incident:** trace one affected case to the failing or last verified boundary;
  correlate time, safe IDs and data version. Separate current recovery from
  historical cause; verify failure-to-recovery after an authorized fix.

Switch routes when the phase changes. A plan, readiness or status check does not
authorize external writes; local changes do not authorize publication.

## Load only relevant risk checks

Use the references that match the risk. Routine, reversible changes with no
additional risks need no extra reading.

- [State and effects](references/state-and-effects.md): writes, retries, concurrency, permissions, stale state or restored data.
- [Compatibility and recovery](references/compatibility-and-recovery.md): schema/version changes, migration, external consumers, irreversible or release operations.
- [Visible and exported output](references/visible-and-exported-output.md): UI, files, media or share/export behavior.
- [Incident evidence](references/incident-evidence.md): uncertain fault or isolated recovery.

Use synthetic data for destructive tests. If evidence is missing, use a safe,
bounded substitute and name its limit. Never weaken checks, inflate timeouts
or conceal skipped tests to obtain a pass.

## Check the evidence

Base each material claim on an observed result for the candidate, target and
scope. A required check or a proposed command cannot establish that it ran.
When code, inputs, fixtures or the environment change, trace what depends on
them. Reuse an earlier result only if it still supports the same claim and
project rules allow it. Mark unsupported claims as unverified and withhold
sign-off when required evidence is missing.

## Final gate for every implementation, fix or refactor

1. **Development Delivery:** validate exact candidate, scope, acceptance, applicable
   project checks and actual output.
2. **Clean Code Review:** review correctness, contracts, errors, maintenance and
   unintended changes in the final diff. Use `clean-code` when available or review
   directly and identify that method. Separate defects from style preferences.

The two reviews may use the same applicable evidence. Reach a separate
conclusion for each, disclose self-review and retain any required independent
review. Fix confirmed findings within authorization. Repeat affected checks and
reviews on the final integrated candidate, including the actual entry point
when its behavior or verification changed.

Mark the change complete only when both reviews and required verification pass.
Report the result, candidate, both conclusions, key evidence and any material
gaps or next steps. Distinguish merge, deployment, availability and end-user
verification.

Read [conditional guidance](references/conditional-guidance.md) only for instruction
maintenance or exposed runtime controls; use [delivery record](references/delivery-record.md)
only for a useful handoff/incident record. [中文流程](references/workflow.zh-CN.md)
and [中文记录](references/delivery-record.zh-CN.md) on request.
