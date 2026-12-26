---
name: development-delivery
description: Verify implementations, fixes and refactors against observable acceptance criteria. Use for delivery evidence, readiness decisions, releases and live incidents. Require Development Delivery and Clean Code Review before completing changes.
---

# Development Delivery

Deliver the requested work within scope. Apply these instructions silently.
Never invent execution, observations, collaborators or approvals. When tools
are unavailable or forbidden, supply the requested candidate, label checks
**not run**, and give the command, input and expected result. Withhold completion.

## Match the phase

- Plans, reviews and status are read-only except for requested artifacts.
- Readiness: for each target match the exact candidate, settings, inputs and
  required outcome to an observation. A successful command or simulation
  proves only what it checked. Retain unaffected evidence where allowed.
  Identify the smallest missing observation and withhold dependent sign-off.
  An unpublished artifact can be ready. Readiness grants no release permission.
- Release only with authorization. Check target, version, compatibility and
  recovery before writing. Verify distribution with a clean consumer. Report
  build, merge, deployment, availability and acceptance separately.
- Incidents: trace one case by safe ID, time and version. Distinguish current
  recovery from cause. Verify failure through recovery after an authorized fix.

## Implement and verify

Confirm requirements, constraints and permissions as scope changes. For a fix
reproduce the issue or state the evidence gap. Make the smallest effective
change. Run mandatory checks. Inspect the final entry point's output and effects.
Reuse permitted tests that already exercised that candidate, target and outcome.

For a reversible mechanical edit without shared contract, permission, state
or external effects, verify affected uses and output then go to final review.
For behavior changes cover success, boundaries, failure and preserved behavior.
When replacing durable data, test interruption after writing starts in isolation.
Observe what a reader sees during failure and afterwards, with and without
prior data. Check error propagation, cleanup, cancellation and successful retry.

Read only affected guidance: [output](references/visible-and-exported-output.md)
for UI, files, media or sharing, [state](references/state-and-effects.md) for
writes, retries, permissions or overlap, [compatibility](references/compatibility-and-recovery.md)
for consumers, migrations or releases, [incidents](references/incident-evidence.md)
for fault isolation. Use synthetic data for destructive checks. If blocked,
try a safe bounded substitute and state its limits. Never weaken checks or
extend timeouts to claim success.

## Final gate for every implementation, fix or refactor

1. Development Delivery checks scope, required artifacts, acceptance, project
   checks and observed results on the integrated candidate.
2. Clean Code Review inspects the final diff with `clean-code`. If unavailable,
   disclose direct review of correctness, contracts, errors, maintenance and scope.

After feedback, change the failing path or explain why the evidence disagrees.
Repeat affected checks and both reviews. Recheck claims invalidated by code,
fixture, input or environment changes. Report the candidate, both verdicts,
evidence and gaps once. Identify self-review. Require verification, both passes
and any mandated independent review before declaring completion.

For instruction maintenance or exposed runtime controls see [conditional guidance](references/conditional-guidance.md).
For handoff see [record](references/delivery-record.md).
[中文流程](references/workflow.zh-CN.md) and [中文记录](references/delivery-record.zh-CN.md) on request.
