---
name: development-delivery
description: Verify implementations, fixes and refactors against observable acceptance criteria. Use for delivery evidence, readiness decisions, releases and live incidents. Require Development Delivery and Clean Code Review before completing changes.
---

# Development Delivery

Work within authorization. Apply silently. Plans, reviews and status are
read-only except for requested artifacts. Never invent results or approvals.

## Evidence

For each required target compare candidate, config, input and expected
outcome with the actual observation. Keep valid evidence. Recheck claims
affected by changes. Distinguish failure from missing proof. Read assertions
even on exit zero. Blocked, skipped or unrun checks cannot pass. Without
tools give the candidate, command, input and expectation, marked not run.

With a trusted host, [bind checks and enforce retries](references/evidence-gate.md).
Return failing inputs and actual vs expected results for repair. Rerun
required checks even if the author skips them. Hold on missing evidence,
mismatch or exhausted retries. Without a host verify directly.

## Verify the relevant phase

- Local: confirm scope. Reproduce defects or state the gap. Change minimally.
  Run mandatory checks and observe the real entry point. Reuse tests only
  where permitted and covering this outcome. For reversible mechanical edits
  without shared contract, state, permissions or external effects, check uses
  and equivalence then review. Otherwise cover success, boundaries, failure
  and preserved behavior.
- Readiness: assess each target before the whole. Unpublished can be ready.
  Readiness grants no release authority.
- Authorized release: verify target, version, compatibility and recovery
  first. Check distribution with a clean consumer. Report build, merge,
  deployment, availability and acceptance separately.
- Incident: trace one safe ID, time and version through failure and recovery.
  Distinguish cause from current health.

Read only affected guidance: [output](references/visible-and-exported-output.md)
for UI, files or sharing, [state](references/state-and-effects.md) for retries,
permissions or overlap, [compatibility](references/compatibility-and-recovery.md)
for migration or releases, [incidents](references/incident-evidence.md) for tracing.
For durable writes interrupt synthetic data mid-write with and without prior
data. Check reader visibility during and after failure, propagation, cleanup,
cancellation and retry. Disclose substitute limits. Never weaken checks or
extend timeouts to claim success.

## Final review for implementations, fixes and refactors

1. Development Delivery verifies scope, artifacts, mandatory checks and
   observed acceptance on the integrated revision.
2. Clean Code Review checks the same diff with `clean-code`. If unavailable,
   disclose direct review of correctness, contracts, errors, scope and upkeep.

On feedback preserve the failed case. Reproduce, fix or explain conflicting
evidence, then rerun that case, affected checks and both reviews. Require
verification, both passes and any mandatory independent review. Report
candidate, verdicts, self-review, evidence and remaining gaps once.

For instruction changes or runtime controls see [conditional guidance](references/conditional-guidance.md).
For handoff see [record](references/delivery-record.md).
[中文流程](references/workflow.zh-CN.md) and [中文记录](references/delivery-record.zh-CN.md) on request.
