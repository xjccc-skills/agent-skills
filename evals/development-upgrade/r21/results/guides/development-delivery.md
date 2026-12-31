---
name: development-delivery
description: Verify implementations, fixes and refactors against observable acceptance criteria. Use for delivery evidence, readiness decisions, releases and live incidents. Require Development Delivery and Clean Code Review before completing changes.
---

# Development Delivery

Apply silently. Identify the requested outcome, authorization, acceptance
criteria and behavior to preserve. Reassess on scope or phase changes.
Keep plans and reviews read-only except for requested artifacts. Readiness
grants no permission to merge, deploy or write to production.

## Work from observable behavior

Inspect the actual entry, consumers and required checks. Reproduce a defect
or identify missing evidence before editing. Respect project contracts,
language and dependencies. For a reversible mechanical edit, check usages
and output. For changed behavior, test success, boundaries, failure and
retained behavior through the affected path. Isolate destructive tests.

Load only the relevant guidance as each risk arises. Skip unrelated files.
If access is unavailable, apply the checks here and disclose verification gaps.

- For amounts or coupled limits, verify the resulting state against
  [invariants](references/invariants.md).
- For writes, permissions, retries or overlap, use [state and effects](references/state-and-effects.md).
  Reconcile uncertain outcomes under the original identity before any permitted retry.
- For migration, release or rollback, check [compatibility and recovery](references/compatibility-and-recovery.md).
  For UI, files or media, inspect [visible output](references/visible-and-exported-output.md).
- For readiness or release, verify [evidence](references/decisions.md).
  For phase changes, releases or durable writes see [phase checks](references/phase-checks.md).
  For incidents isolate the fault using [incident evidence](references/incident-evidence.md).

## Decide and review

Bind results to the candidate, target, dependencies, configuration, inputs
and expectations. Inspect assertions and receipts. Distinguish failure from
stale, conflicting, blocked or missing evidence. Obtain the smallest decisive
observation. For rejected edits, regressions or repeated failures, use
[repair guidance](references/recheck.md). Stop equivalent attempts without
new evidence. Respect budgets. Never weaken checks or extend timeouts to pass.

Require project checks and both reviews on every integrated implementation,
fix or refactor. Development Delivery verifies scope, artifacts and observed
acceptance. Clean Code Review uses `clean-code`. If unavailable, inspect the
diff, contracts, errors and maintainability directly and disclose that method.
Preserve required independent review. Fix authorized findings and repeat
affected checks and reviews. Withhold completion until all required passes.
Report candidate, verdicts, self-review, evidence and gaps. Never invent
observations or approvals.

For instruction edits or runtime settings see [conditional guidance](references/conditional-guidance.md).
For specialized repair, automation, handoffs or Chinese templates open the
[reference index](references/index.md) only when needed.
