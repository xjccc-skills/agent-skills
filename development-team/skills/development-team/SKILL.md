---
name: development-team
description: Coordinate an explicitly requested development team or independent responsibilities that benefit from parallel work. Assign owners, integrate changes and resume interrupted work.
---

# Development Team

## Choose work and owners

Read the request, project instructions, current revision and entry points.
Agree on goal, action (plan, build, review, verify or release), permitted writes,
real targets, affected contracts and observable acceptance. Plan/review stays
read-only except for requested artifacts; approvals and limits travel with every
assignment. Resolve conflicting target evidence from the actual build; a dependency
alone is not a platform.

Coordinate a team when requested. Otherwise, use one role unless separate
workstreams can each be verified and the expected benefit justifies handoff
and integration costs. When edits depend on each other, independent investigation
or review can still run in parallel where supported.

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

Before dependent edits, settle shared decisions that could force multiple
owners to redo work. Use a shared example covering success and relevant
failure or recovery. While a decision is open, continue work that does not
depend on it.

Assign one writer per path, including types, generated files and migrations.
Serialize overlaps and leave unaffected layers alone. Distinguish embedded-page
behavior from host or bridge lifecycle. Give shared implementations one owner
and verify each affected target.

Give each participant the shared example, their goal, permitted paths, limits
and expected evidence. Pass along only guidance that affects their work. One
coordinator owns integration and cross-role verification. Give reviewers the
candidate and raw evidence without a prescribed verdict. Disclose self-review.

For independent investigations, assign one owner per evidence boundary, such
as transport or service receipt. Share safe case IDs, time range and version.
Avoid duplicate requests and production operations.

The integrator reconciles returned work with the current tree. Recheck any
assumptions affected by other changes. For changes, exercise the shared
example through the integrated entry point. A mock alone cannot verify
the connection. Use role results as evidence for the final integrated decision.

## Resume and finish

Checkpoint only when useful in the project-approved record or conversation:
revision, local changes, decisions, completed checks/evidence, owners, open risks
and next safe step. Omit secrets and user data. Do not require tracking files.
Before resuming, check current tree, scope, external state and stale evidence.

For every implementation, fix or refactor, complete Development Delivery and
Clean Code Review on the integrated candidate. If a workflow is unavailable,
perform its checks directly and disclose the fallback. Retain any required
independent review. Verify required deliverables, acceptance and actual
outputs. Inspect the final diff for correctness, contracts, errors, maintenance
and scope. Fix confirmed authorized issues and repeat affected checks and
reviews. Both reviews and required verification must pass before completion.

Give one integrated report with evidence, gaps, pending decisions and both
review outcomes for changes. Distinguish merge, deployment and availability.
Stay within authorization.
