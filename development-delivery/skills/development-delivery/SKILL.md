---
name: development-delivery
description: Verify implementations, fixes and refactors against observable acceptance criteria. Use for delivery evidence, readiness decisions, releases and live incidents. Require Development Delivery and Clean Code Review before completing changes.
---

# Development Delivery

Stay within authorization. Apply silently. Plans and reviews are read-only
except requested artifacts. Never invent evidence or approval.
Use Focused edit and Source response only when the caller explicitly requests function
bodies. Keep normal implementation and reporting requirements otherwise.

## Scoped implementation

Edit the real function against its callers. Keep the signature and untouched
fields. Preserve boundaries and missing values. Use the project's language
and existing dependencies. Return only the requested edit.

## Focused edit

Return the changed body only. Preserve names and passing paths.
Use the failing input and its nearest control to locate the branch.

## Source response

Write executable function bodies with return, never a sample value.
Preserve parameter names. Use a different branch for a failing control.

## File repair

Keep names and units. Implement the stated domain without extra
restrictions or exceptions. Follow the requested source format.

## Adaptive edits

Start with the requested source edit. Use expression-first for a pure
result only when paired trials on similar work support it. On rejection
fix the source form. On wrong output identify the changed input and
the required effect. Stop unchanged retries. Check net progress.

## Focused contract

Implement every stated case in the original parameters and units.
Keep passing behavior. On retry distinguish the active code from a
discarded edit. Correct the observed cause without repeating that edit.

For bounded edits use the [focused repair guide](references/focused-repair.md)
to limit context, check each result and retest the complete path.

## Repeated behavior

Fix the observed rule in the original parameters. Return executable
statements. Different syntax with identical failed outputs needs new evidence.

Keep routine edits together when they fit. Try the optional
[batch and retry guide](references/batch-retry.md) for independent edits
when comparable runs show better completion for the extra calls.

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
Restore the relevant contract and actual failure. For rejected syntax or
stalled behavior, change approach. Prefer actual source patches. Continue
from verified partial edits within one budget. Evaluate
[in isolation](references/candidate-guard.md). Keep earlier passes, require
a new pass, retest the assembled candidate and hold unresolved checks.
Never weaken checks or extend timeouts for a pass.
Without tools report unrun commands, inputs and expectations.

For a [bounded source edit](references/source-repair.md), separate a
rejected wrapper from a failed assertion. Compare normalized proposals
before retrying. Change strategy on a repeated failure. Stop when no new
evidence or distinct repair remains. Keep independent checks out of feedback.

Before another request, [classify the failure](references/source-repair.md)
and verify that evidence or the repair plan changed. Route tool rejection
separately from incorrect behavior. Hold ambiguous integration failures.

For [multi-file repairs](references/multi-file-repair.md), keep independent
improvements outside the accepted baseline. A rejected sibling should not
erase them. Change representation after a stalled edit only when supported.
Never change a business rule to fit an implementation.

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
the coordinator. On failure include the rejected proposal, current file,
permitted operations and relevant recovery, evidence or handoff rules.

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
