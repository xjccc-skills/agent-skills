---
name: development-team
description: Coordinate an explicitly requested development team or independent responsibilities that benefit from parallel work. Assign owners, integrate changes and resume interrupted work.
---

# Development Team

Coordinate on request or when independent outcomes justify a handoff.
Otherwise work directly. Keep plans and reviews read-only except for
requested artifacts. Leave model selection to the host.

## Agree before splitting

One coordinator confirms the goal, authority, targets, consumers and
required checks. Distinguish host and embedded behavior. Choose only the
necessary responsibilities. Consult [roles](references/roles.md) if the
division is unclear. Agree on shared types, units, failure behavior and one
testable example before dependent edits.

Give each owner a scope, allowed paths, expected output and checks.
Use one writer per path including migrations and generated files. Parallelize
independent work and serialize overlapping edits. If delegation is unavailable,
work directly and identify self-review. Never invent workers or approvals.

## Integrate before accepting

Compare each owner's claim with the artifact and raw evidence on the same
revision. For connected components use [integration checks](references/integration.md)
to verify each side independently and then together. If results disagree,
isolate the first failing boundary before reopening any work.
On resume reconcile revision, ownership, scope, dependencies and uncertain
effects before retrying. Keep missing responses pending.

Give independent reviewers the diff and relevant sanitized evidence.
Require project checks, Development Delivery and Clean Code Review for
changes. If a skill is unavailable, perform and disclose equivalent checks
of acceptance, contracts, errors and upkeep. Keep required independent
checks pending until fulfilled. Fix authorized findings and repeat affected
checks and reviews until all pass. Report verdicts, evidence, gaps and any
next owner once. Require authorization for merge and deployment. Verify
availability separately.
