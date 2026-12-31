---
name: development-delivery
description: Verify implementations, fixes and refactors against observable acceptance criteria. Use for delivery evidence, readiness decisions, releases and live incidents. Require Development Delivery and Clean Code Review before completing changes.
---

# Development Delivery

Apply silently. Identify the requested deliverable, observable acceptance,
unchanged behavior and authorization from the request and project. Reassess
when scope or phase changes. Keep plans and reviews read-only except for
requested artifacts. Readiness grants no permission to merge or release.

## Choose checks by impact

Inspect the entry point, consumers and project checks. For a defect,
reproduce it or identify missing evidence before editing. Preserve the
project's language, dependencies and contracts outside the requested change.

- For a reversible mechanical edit without shared contracts, state,
  permissions or external effects, compare usages and output.
- For behavior changes, verify success, boundaries, failure and retained
  behavior through the affected entry point. Check relevant side effects.
- Even for a small edit, check [state](references/state-and-effects.md)
  for writes, retries, permissions or overlap. Reconcile uncertain effects
  using the original operation ID. Retry only when the contract allows it.
  For recovery check eligibility, selected value and fallback separately.
- Use [phase checks](references/phase-checks.md) for readiness, release,
  incidents or durable writes. Check [compatibility](references/compatibility-and-recovery.md)
  for migrations and releases, [visible output](references/visible-and-exported-output.md)
  for UI, files or media, and [incident evidence](references/incident-evidence.md)
  for fault isolation. Use isolated synthetic data for destructive tests.

## Decide from evidence

Bind observations to the candidate, dependencies, target, configuration,
input and expectation. Inspect actual assertions and receipts even on exit
zero. Reuse matching evidence only when permitted. When the checks pass,
go directly to final review. Otherwise diagnose the first unresolved issue.

1. **Missing or conflicting evidence.** Get the smallest decisive observation.
   Separate actual failures from stale, skipped, blocked or unrun checks.
   If tools are unavailable, report unrun commands, inputs and expectations.
2. **Rejected edit.** Compare the diagnostic and rejected proposal with the
   active file, language, signature and allowed operations. Correct the form
   and compile or parse before drawing conclusions about behavior.
3. **Wrong behavior.** Locate the first divergence. Pair the failure with a
   nearby input that changes one relevant condition. Preserve working peers
   and recheck callers and integration. Keep held-out cases out of feedback.
4. **Repeated failure.** Compare typed outcomes by stable check ID on the
   same inputs and dependencies. Keep verified gains separate from rejected
   edits. A regression blocks acceptance even if more checks pass. When
   behavior repeats, change the hypothesis, isolate a dependency or seek
   independent review. Stop equivalent attempts without new evidence or a
   distinct plan. Respect the budget and keep unresolved work open.

## Final review

For every implementation, fix or refactor, require project checks and both
reviews on the integrated candidate.

- **Development Delivery** verifies scope, artifacts and observed results
  against the acceptance criteria.
- **Clean Code Review** uses `clean-code`. If unavailable, inspect the diff,
  contracts, errors and maintainability directly and disclose that method.

Preserve required independent review. Fix authorized findings and repeat
affected checks and reviews. Never weaken assertions or extend timeouts to
claim success. Withhold completion until all required checks and reviews
pass. Report candidate, verdicts, self-review, evidence and gaps together.
Never invent observations or approvals.

## Optional guidance

Load only what the task needs. Keep authorization and final reviews with
the coordinator. Give each worker the relevant contract, scope and checks.

- Match [constrained outputs](references/output-contract.md) to the requested
  format. For a [focused edit](references/focused-repair.md), return only a
  function body when explicitly requested. See [source repair](references/source-repair.md)
  for rejected or stalled patches.
- For [multi-file changes](references/multi-file-repair.md), keep coupled
  edits together. Shrink [independent batches](references/batch-retry.md)
  after incomplete results. For automated verification see
  [candidate checks](references/candidate-guard.md) and [receipt checks](references/evidence-gate.md).
- For instruction changes or runtime controls see [conditional guidance](references/conditional-guidance.md).
  Use a [delivery record](references/delivery-record.md) for handoffs,
  and [中文流程](references/workflow.zh-CN.md) or
  [中文记录](references/delivery-record.zh-CN.md) on request.
