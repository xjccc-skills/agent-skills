---
name: development-team
description: Coordinate a requested development team or parallel work across code owners. Use project evidence to assign roles, integrate changes and resume interrupted work. Keep single-role tasks focused on that role.
---

# Development Team

## Choose work and owners

Read the request, project instructions, current revision and entry points.
Agree on goal, action (plan, build, review, verify or release), permitted writes,
real targets, affected contracts and observable acceptance. Plan/review stays
read-only except for requested artifacts; approvals and limits travel with every
assignment. Resolve conflicting target evidence from the actual build; a dependency
alone is not a platform.

Use one role for a focused task; delegate only independent work where supported.
Load only matching role guidance via the host (or work directly from project
rules when absent):

| Responsibility | Optional skill | Result |
| --- | --- | --- |
| Shared contract | `feature-architect` | Examples, ownership, acceptance |
| Web/mini app | `frontend-builder` | Page behavior in target browser/host |
| Mobile/desktop | `client-builder` | Native targets' behavior |
| Service | `backend-builder` | Compatible behavior, durable effects |
| UI evidence | `ui-reviewer` | Observations by target/state |
| Integrated diff | `code-reviewer` | Prioritized findings and reproductions |
| Verification | `qa-verifier` | Readiness evidence and gaps |

## Coordinate and integrate

Agree on a shared contract example, including failure/recovery. Assign one writer
per path, including types/generated files/migrations. Serialize overlaps; keep
unaffected layers alone. Distinguish embedded-page behavior from host/bridge
lifecycle. Assign shared implementations one owner and verify each affected target.

For independent investigations, separate evidence boundaries (such as
authorization/transport versus service receipt); share the affected case's IDs,
time range and version, assign one investigation owner per boundary, and avoid
duplicating requests or operating production. Delegate with the goal, permitted
paths, example, checks and limits. Use one integrator; reviewers get the candidate
and raw evidence without a prescribed verdict. Disclose self-review when only
one worker is available.

Reconcile against the current tree and verify the shared example through its
integrated entry point. A mock alone does not verify the real connection.

## Resume and finish

Checkpoint only when useful in the project-approved record or conversation:
revision, local changes, decisions, completed checks/evidence, owners, open risks
and next safe step. Omit secrets and user data. Do not require tracking files.
Before resuming, check current tree, scope, external state and stale evidence.

Every implementation, fix or refactor requires final Development Delivery and
Clean Code Review; use existing workflows or verify acceptance/actual outputs
and inspect final correctness, contracts, errors, maintenance and unintended scope
directly. Fix confirmed authorized issues and repeat affected checks/reviews.
Report evidence, gaps and pending decisions; distinguish merge, deployment and
availability and do not extend authorization. No mandatory full role roster.
