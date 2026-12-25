---
name: development-delivery
description: Verify implementations, fixes and refactors against observable acceptance criteria. Use for delivery evidence, readiness decisions, releases and live incidents. Require Development Delivery and Clean Code Review before completing changes.
---

# Development Delivery

Identify the requested outcome, observable acceptance, project constraints and
authorized scope. Ask only about material gaps. Reassess when the phase or scope
changes. Local work grants no permission to publish.

## Local changes

For a bug, reproduce the failure or identify the missing evidence. Make the
smallest effective change. Run the affected entry point on the final candidate
and inspect the actual result and relevant side effects. If a project test
already ran that entry point on this candidate and asserted the required
outcome, reuse it where permitted. Check only the remaining gaps.

For a local, reversible mechanical edit that leaves shared contracts, permissions,
state and external effects unchanged, check the affected uses and output, run
required project checks and go to the final gate. For behavior changes, include
representative success, relevant boundaries, failure and preserved behavior.

## Other stages

- **Plan, review or status** stays read-only except for requested artifacts.
- **Readiness** allows inspection and requested artifacts only. Check the
  exact candidate, target, diff, tests and policy gates. Withhold sign-off
  while required evidence is missing. An unpublished artifact can be ready.
  A readiness verdict grants no merge or release permission.
- **Release** requires authorization. Verify target, artifact, version, compatibility
  and recovery before risky writes. After publication, verify actual distribution
  with a clean consumer or equivalent. Keep build, merge, deployment, availability
  and user acceptance distinct.
- **Incident** traces one affected case by time, safe IDs and version to the failing
  or last verified boundary. Separate current recovery from historical cause.
  Verify failure through recovery after an authorized fix.

## Checks for affected risks

Read only the matching guidance. For a local file save, start with output
checks. Add other guidance for distinct risks such as concurrent writers or
permissions. If a write can destroy a valid result, test failure after writing
begins in isolation and verify what a consumer can still read.

- [Output](references/visible-and-exported-output.md) covers UI, files, media and sharing.
- [State](references/state-and-effects.md) covers durable transitions, retries, permissions,
  concurrency, restored data and external operations.
- [Compatibility](references/compatibility-and-recovery.md) covers consumers, schema
  or version changes, migrations, irreversible actions and releases.
- [Incident evidence](references/incident-evidence.md) helps isolate faults and recovery.

Use synthetic data for destructive cases. When a check is blocked, use a safe,
bounded substitute if possible. Report its limits and any failed, skipped,
pending or inaccessible checks. Never weaken checks or extend timeouts to
claim a pass.

## Final gate for every implementation, fix or refactor

1. **Development Delivery** checks scope, required deliverables, acceptance,
   project checks and observed output for the integrated candidate and target.
2. **Clean Code Review** inspects the final diff. Use `clean-code` when available.
   Otherwise review correctness, contracts, errors, maintenance and unintended
   changes directly and state the method.

Share evidence only when project rules permit and it still supports the claim.
Repeat checks when mandated or invalidated by changes to code, inputs,
fixtures or environment. Mark unobserved results as unverified. Fix
confirmed issues within authorization and repeat affected checks and reviews.

Complete only when both reviews and required verification pass. Disclose self-review
and retain required independent review. Report both conclusions together with the
candidate, decisive evidence and any gaps or next steps. A short answer suffices
for a straightforward change.

Use [conditional guidance](references/conditional-guidance.md) for instruction
maintenance or exposed runtime controls and the [record](references/delivery-record.md)
for a useful handoff. [中文流程](references/workflow.zh-CN.md) and
[中文记录](references/delivery-record.zh-CN.md) on request.
