---
name: development-delivery
description: Verify implementations, fixes and refactors. Assess evidence, readiness, releases and incidents.
---

# Development Delivery

Confirm scope, authority and acceptance. Preserve unrelated work.
Plans and reviews allow only requested artifacts. Readiness grants
no merge, deployment or production writes.

Route by the action requested across the whole message. For advice on
whether to ship, switch over or expand a rollout, read [readiness](references/decisions.md).
Quoting or editing that question alone needs no rollout assessment.
Keep other requested reviews and checks. Use the highest level across
active tasks. Skip examples and excluded work. Reuse pages in session.

- L0 Facts or mechanical text. Verify output.
- L1 Local edits. Check uses and prior passes.
- L2 Trace risks. Read relevant pages together.
- L3 Coordinate requested teams or useful parallel work.

Trace old behavior. Verify integrated outputs. Before delivery,
check edit scope, schema and limits. Count all AST nodes if bounded.
Changes require project checks, Development Delivery and Clean Code
Review via `clean-code`. Fix authorized issues and repeat affected
checks and reviews until all pass. Report evidence, substitutes and gaps.

## Risk and failure

Test success, rejection and boundaries. Isolate test writes. Resolve
uncertain effects by original ID before retrying. Match environment and
inputs. Separate facts, predictions and conflicts. Verify actual outputs
independently. Disclose self-review. Await required independent
reviews. Never invent evidence or approval.

- [Amounts and limits](references/invariants.md)
- [Writes, races, permissions and retries](references/state-and-effects.md)
- [Compatibility, migration and rollback](references/compatibility-and-recovery.md)
- [UI and exports](references/visible-and-exported-output.md)
- [Release and durable writes](references/phase-checks.md)
- [Incidents](references/incident-evidence.md)
- [Instructions and settings](references/conditional-guidance.md)
- [Repairs and handoffs](references/index.md)

[Diagnose failures](references/recheck.md). Respect budgets. Retry only
with new evidence. Never weaken checks or extend timeouts to pass.
