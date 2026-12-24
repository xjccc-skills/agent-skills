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
- **Readiness:** inspect exact candidate, target, diff, applicable tests and policy
  gates. Distinguish passed, failed, skipped, pending and inaccessible. Reassess
  after changes; pre-publish evidence need not include a published artifact.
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

Routine, reversible changes use the route and final gate alone. Add only the
reference(s) matching the actual risk; do not load the whole reference directory.

- [State and effects](references/state-and-effects.md): writes, retries, concurrency, permissions, stale state or restored data.
- [Compatibility and recovery](references/compatibility-and-recovery.md): schema/version changes, migration, external consumers, irreversible or release operations.
- [Visible and exported output](references/visible-and-exported-output.md): UI, files, media or share/export behavior.
- [Incident evidence](references/incident-evidence.md): uncertain fault or isolated recovery.

Use synthetic data for destructive tests. If evidence is missing, use a safe,
bounded substitute and name its limit. Never weaken checks, inflate timeouts
or conceal skipped tests to obtain a pass.

## Final gate for every implementation, fix or refactor

1. **Development Delivery:** validate exact candidate, scope, acceptance, applicable
   project checks and actual output.
2. **Clean Code Review:** review correctness, contracts, errors, maintenance and
   unintended changes in the final diff. Use `clean-code` when available or review
   directly and identify that method. Separate defects from style preferences.

Fix confirmed in-scope findings; repeat affected checks and reviews on the final
candidate. Complete only when both reviews and required verification pass.
Report result, candidate, both review outcomes, evidence and material gaps with
next steps; keep merge, deployment, availability and end-user verification distinct.

Read [conditional guidance](references/conditional-guidance.md) only for instruction
maintenance or exposed runtime controls; use [delivery record](references/delivery-record.md)
only for a useful handoff/incident record. [中文流程](references/workflow.zh-CN.md)
and [中文记录](references/delivery-record.zh-CN.md) on request.
