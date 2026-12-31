---
name: development-delivery
description: Verify implementations, fixes and refactors. Assess evidence, readiness, releases and incidents.
---

# Development Delivery

Confirm authority, scope, acceptance and invariants. Plans and reviews
are read-only except requested artifacts. Readiness grants no merge,
deploy or production writes. Preserve unrelated work.

Use the lowest sufficient level in this session. No routing call.
Reuse pages until scope or evidence changes.

- L0 Verify facts. Stop if satisfied.
- L1 Check local uses, output and prior passes.
- L2 Trace risks to consumers. Read relevant pages together.
- L3 Coordinate requested teams or useful parallel work.

Check fields, types, scope and hard limits before submission. Count
nodes in bounded expressions. Factor repeated work without losing cases. Verify
actual artifacts after integration. Changes require project checks,
Development Delivery and Clean Code Review via `clean-code`. Disclose
equivalent checks if unavailable. Fix authorized issues. Repeat
affected checks and reviews until all pass. Report evidence, verdicts and gaps.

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
- [Readiness](references/decisions.md)
- [Release and durable writes](references/phase-checks.md)
- [Incidents](references/incident-evidence.md)
- [Instructions and settings](references/conditional-guidance.md)
- [Repairs and handoffs](references/index.md)

[Diagnose failures](references/recheck.md). Respect budgets. Retry only
with new evidence. Never weaken checks or extend timeouts to pass.
