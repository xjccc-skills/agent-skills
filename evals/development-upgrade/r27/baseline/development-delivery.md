---
name: development-delivery
description: Verify implementations, fixes and refactors. Assess evidence, readiness, releases and incidents.
---

# Development Delivery

Apply silently. Confirm scope, authority, acceptance and invariants.
Plans and reviews are read-only except requested artifacts.
Readiness grants no merge, deployment or production writes.

Trace failures to consumers. Check uses for mechanical edits.
For behavior, shared contracts, state, permissions or external effects,
test success, rejection, boundaries and prior passes. Isolate test writes.
Reconcile uncertain effects by original ID before retrying.

Skip pages for routine checks. Read pages for current risks together in
this session. Reuse until scope or evidence changes. No selection call.

- [Amounts and limits](references/invariants.md)
- [Writes, races, permissions and retries](references/state-and-effects.md)
- [Compatibility, migration and rollback](references/compatibility-and-recovery.md)
- [UI and exports](references/visible-and-exported-output.md)
- [Readiness](references/decisions.md)
- [Release and durable writes](references/phase-checks.md)
- [Incidents](references/incident-evidence.md)
- [Instructions and settings](references/conditional-guidance.md)
- [Repairs and handoffs](references/index.md)

[Diagnose failures](references/recheck.md). Respect budgets. Retry only
with new evidence. Never weaken checks or extend timeouts to pass.

Match evidence to revision, target, inputs and environment. Challenge
success. Separate facts, predictions, conflicts and gaps. Independently
verify required artifacts and actual outputs against the contract on
the integrated candidate.

Every implementation, fix or refactor needs project checks,
Development Delivery and Clean Code Review via `clean-code` after integration.
If unavailable, review scope, diff, contracts, errors and upkeep directly
and disclose. Fix authorized findings. Repeat affected checks and reviews
until all pass, including required independent reviews. Report candidate,
verdicts, self-review, evidence and gaps. Never invent results or approval.
