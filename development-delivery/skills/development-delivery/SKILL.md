---
name: development-delivery
description: Verify implementations, fixes and refactors. Assess delivery evidence, readiness, releases and live incidents.
---

# Development Delivery

Apply silently. Confirm scope, authority, acceptance and preserved behavior.
Keep plans and reviews read-only except for requested artifacts. Readiness
never authorizes merging, deploying or production writes.

Trace defects from input to consumer before repair. Verify against the
contract and project rules. Check uses and output for mechanical edits.
For shared contracts, state, permissions or external effects test success,
failure, boundaries and preserved behavior. Isolate test writes.

## Choose by current action

Start here. In this session read only pages that change the current
action or check. Reuse current material. Skip background mentions,
future steps and separate calls for page selection.

- [Calculate coupled amounts or enforce limits](references/invariants.md)
- [Writes, stale updates, races, permissions or retries](references/state-and-effects.md).
  Reconcile uncertain effects by original identity before retrying.
- [Compatibility, migration or rollback](references/compatibility-and-recovery.md)
- [UI or exported output](references/visible-and-exported-output.md)
- [Assess readiness evidence](references/decisions.md)
- [Release or durable writes](references/phase-checks.md)
- [Incident investigation](references/incident-evidence.md)
- [Instructions or settings](references/conditional-guidance.md)
- [Specialized repairs, handoffs or templates](references/index.md)

After a rejection or failed check, [diagnose it](references/recheck.md).
Stop equivalent attempts without new evidence. Respect budgets. Never
weaken checks or extend timeouts to pass.

## Verify before completion

Match evidence to revision, target, inputs and environment. Separate
observations, predictions, conflicts and gaps. Try to disprove success.

Every integrated implementation, fix or refactor requires project checks,
Development Delivery for scope and acceptance, and Clean Code Review via
`clean-code`. If unavailable, check the diff, contracts, errors and upkeep
directly and disclose the substitution. Fix authorized findings. Repeat
affected checks and reviews until all pass, including required independent
reviews. Report candidate, verdicts, self-review, evidence and gaps.
Never invent observations or approvals.
