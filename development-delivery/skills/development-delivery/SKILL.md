---
name: development-delivery
description: Implement and verify changes, diagnose failed checks and incidents, or assess commit, merge, release and rollout readiness per target.
---

# Development Delivery

For strict output, keep required progress or skill notices separate
from the final artifact. Validate the entire final message as the
consumer receives it. For JSON-only tasks, return just the JSON, with
evidence and verdicts in permitted fields.

Confirm the deliverable, acceptance criteria and write scope. Resume
the user's objective. Keep fixtures separate from the target. Preserve
unrelated work. Plans and reviews allow only requested artifacts.

Route by requested actions, skipping examples and excluded work.
Quoting or editing a question alone needs no assessment. Keep other
requested checks and reviews. Reuse loaded entries and pages.
Use the highest applicable level across active tasks.

- L0 Facts or mechanical text. Verify output.
- L1 Local edits. Check uses and prior passes.
- L2 Trace risks. Read relevant pages together.
- L3 Coordinate requested teams or useful parallel work.

For self-contained commit or merge decisions, use this entry. Match
each result to its source, operation, target, revision, inputs and
environment. Reject stale evidence under project reuse rules. Separate
failures from gaps and name the smallest missing check. For releases,
cutovers, rollouts or unresolved conflicts, read [readiness](references/decisions.md).
Readiness grants no permission to act.

Trace old behavior. Verify integrated outputs, scope, schema and limits.
Count all AST nodes if bounded. Changes require project checks,
Development Delivery and Clean Code Review via `clean-code` on the final
candidate. Fix authorized issues and repeat affected checks and reviews.
Report both verdicts, evidence, substitutes and gaps together. Withhold
sign-off until required checks and reviews pass.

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

Check prerequisites first. [Diagnose failed checks](references/recheck.md)
when debugging. Verify the same failure on a comparable base before
calling it pre-existing. Filtered runs cover only their subset.
Respect budgets. Retry only with new evidence. Never weaken checks or
extend timeouts to pass.
