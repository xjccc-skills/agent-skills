---
name: development-delivery
description: Verify implementations, fixes and refactors against observable acceptance criteria. Use for delivery evidence, readiness decisions, releases and live incidents. Require Development Delivery and Clean Code Review before completing changes.
---

# Development Delivery

Deliver the requested work within scope. Apply these instructions silently.
Report only observed actions. For each required check use its current
receipt: passed, failed, blocked, skipped or not run. Read the actual
assertion or result even on exit zero. A skipped check gives no pass.
Without tools, provide the candidate, command, input and expected result,
label it not run and withhold completion. Never invent approvals or reviews.

## Match the phase

- Plans, reviews and status are read-only except for requested artifacts.
- Readiness: decide per target before deciding the whole. Compare the
  observed version, configuration, input and output with the current
  requirement. Keep matching observations. A changed dependency invalidates
  only affected claims. For each gap name the smallest missing observation.
  Distinguish absent evidence from an observed defect. Hold dependent
  sign-off if any required outcome is missing or wrong. A ready artifact
  can be unpublished. Readiness grants no release permission.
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

On feedback, replay the reported case on the prior candidate. Correct its
cause or document contrary evidence. Verify the same case on the revision,
then repeat affected checks and both reviews. Keep the original result and
state what changed. If unresolved, report it as open. Report the candidate, both verdicts,
evidence and gaps once. Identify self-review. Require verification, both passes
and any mandated independent review before declaring completion.

For instruction maintenance or exposed runtime controls see [conditional guidance](references/conditional-guidance.md).
For handoff see [record](references/delivery-record.md).
[中文流程](references/workflow.zh-CN.md) and [中文记录](references/delivery-record.zh-CN.md) on request.
