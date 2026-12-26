---
name: development-delivery
description: Verify implementations, fixes and refactors against observable acceptance criteria. Use for delivery evidence, readiness decisions, releases and live incidents. Require Development Delivery and Clean Code Review before completing changes.
---

# Development Delivery

Stay within authorization. Apply silently. Plans and reviews are read-only
except requested artifacts. Never invent evidence or approval.

## Local work

Confirm scope, reproduce defects or state gaps, then change minimally.
Check callers and equivalence for reversible mechanical edits. Otherwise
test success, boundaries, failure and preserved behavior at the real entry.

## Recovery

For recovery separate eligibility, selection and fallback. Replace only
when every prerequisite holds. Keep valid zero distinct from absence.

## Constrained edits

For constrained edits [validate the output](references/output-contract.md)
before writing. Separate each decision, then test the assembled artifact.
A valid format or a successful preview cannot prove target acceptance.

## Evidence

Bind each observation to the candidate, target, config, input and expected
result. Inspect assertions even on exit zero. Reuse only permitted matching
evidence. [Enforce retests](references/evidence-gate.md) or verify directly.
Keep applicable failures distinct from stale or missing proof. Use trusted
receipts over claims. Hold on conflicts, mismatch, blocked or missing checks.

## Retry

Pair a failure with a one-condition contrast. Rerun affected checks.
Compare actual results, including previously passing cases. With no change
in behavior stop repeating that approach. Keep the failure open.
Never weaken checks or extend timeouts for a pass.
Without tools report unrun commands, inputs and expectations.

## Final review

For every implementation, fix or refactor, require project checks and both
reviews on the integrated revision. Development Delivery verifies scope,
artifacts and acceptance. Clean Code Review uses `clean-code` or disclosed
direct checks of contracts, errors, scope and upkeep. Preserve independent
review requirements. After fixes rerun failures and affected checks and
repeat reviews. Report candidate, verdicts, self-review, evidence and gaps.

## Load applicable checks only

For a narrow worker send only the relevant instructions and its file,
allowed operations and checks. Keep authorization and both reviews with
the coordinator. Load recovery, evidence and retry details when triggered.

- [Phase checks](references/phase-checks.md) for readiness, release, incidents
  or durable writes. Readiness never authorizes release.
- [State](references/state-and-effects.md) for recovery, writes, permissions,
  overlap or retry. [Compatibility](references/compatibility-and-recovery.md)
  for migration or release.
- [Output](references/visible-and-exported-output.md) for UI, files or sharing.
  [Incidents](references/incident-evidence.md) for tracing.
- [Instructions or settings](references/conditional-guidance.md) when changed.
  [Record](references/delivery-record.md) for handoff.
  [中文流程](references/workflow.zh-CN.md) and [中文记录](references/delivery-record.zh-CN.md) on request.
