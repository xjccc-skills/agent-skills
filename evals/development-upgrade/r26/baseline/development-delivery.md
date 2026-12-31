---
name: development-delivery
description: Verify implementations, fixes and refactors. Assess delivery evidence, readiness, releases and live incidents.
---

# Development Delivery

Apply silently. Confirm scope, authority, acceptance and invariants.
Keep plans and reviews read-only except for requested artifacts.
Readiness grants no merge, deployment or production writes.

Trace failures to consumers. Check outputs against the contract.
For mechanical edits verify uses. For behavior, shared contracts, state,
permissions or external effects test success, rejection, boundaries
and retained cases. Isolate test writes.
Resolve uncertain effects by original identity before retrying.

## Choose by current action

For routine checks use this entry. For active risks read matching
pages together in this session. Reuse until scope or evidence changes.
No separate selection call.

- [Amounts and limits](references/invariants.md)
- [Writes, races, permissions and retries](references/state-and-effects.md)
- [Compatibility, migration and rollback](references/compatibility-and-recovery.md)
- [UI and exports](references/visible-and-exported-output.md)
- [Readiness](references/decisions.md)
- [Release and durable writes](references/phase-checks.md)
- [Incidents](references/incident-evidence.md)
- [Instructions and settings](references/conditional-guidance.md)

For deeper repairs or handoffs see the [index](references/index.md).
[Diagnose failures](references/recheck.md). Respect budgets.
No repeat without new evidence. Never weaken checks or extend timeouts to pass.

## Verify before completion

Challenge success against revision, target, inputs and environment.
Separate facts, predictions, conflicts and gaps. Every implementation,
fix or refactor needs project checks, Development Delivery and
Clean Code Review via `clean-code` on the integrated candidate. If unavailable,
review scope, diff, contracts, errors and upkeep directly and disclose.
Fix authorized findings. Repeat affected checks and reviews until all
pass, including required independent reviews. Report candidate, verdicts,
self-review, evidence and gaps. Never invent results or approval.
