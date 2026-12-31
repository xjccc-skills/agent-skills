---
name: development-team
description: Coordinate a requested development team or parallel work across code owners. Use project evidence to assign roles, integrate changes and resume interrupted work. Keep single-role tasks focused on that role.
---

# Development Team

## Agree on the result

Read the request, applicable instructions and current changes. Establish the requested action (plan, build, review, verify or release), allowed writes, starting revision, target clients and observable outcomes. Keep planning and review read-only except for expressly requested artifacts. Carry existing approvals and limits into every assignment.

## Match work to the project

Trace the requested behavior to its entry points. Check the nearest project instructions, build targets, manifests, source and tests for the actual runtime and verification commands. A dependency in a workspace root alone does not establish the target. If the evidence conflicts, resolve it from the active build or ask only if the choice affects the result.

Assign only the affected responsibilities. A service-only change can skip UI work. For a shared library, CLI or another specialty, use a matching available skill or assign the work directly. Discover skills through the host and prefer this plugin's entries when they fit. If one is absent, do the work from the project rules. No sibling files are required.

| Need | Optional skill | Expected result |
| --- | --- | --- |
| Resolve a shared decision | `feature-architect` | Contract examples, owners and acceptance scenarios |
| Change a web page or mini app | `frontend-builder` | Page behavior in the target browser or host |
| Change a mobile or desktop app | `client-builder` | App behavior on each affected platform |
| Change a service | `backend-builder` | Compatible behavior and durable effects |
| Compare rendered states | `ui-reviewer` | Observations by client and state |
| Inspect the integrated diff | `code-reviewer` | Prioritized risks and reproductions |
| Determine readiness | `qa-verifier` | Evidence and gaps for each required outcome |

## Coordinate changes

- Assign by runtime and ownership. For an embedded page, separate page behavior from app lifecycle or bridge changes. If several targets share one implementation, give it one owner and verify each affected target.
- Agree on a shared example first, including an error or recovery case. Give each changed path one writer, including generated files, shared types and migrations. Serialize overlapping edits. Leave unaffected layers alone.
- Where supported, delegate independent work with the goal, permitted paths, shared example, checks and limits. Assign reviewers the candidate and raw evidence without prescribing a verdict. Keep coordination with one owner. With a single worker, use separate passes and disclose self-review.
- Reconcile returned changes against the current tree. Exercise the shared example through the integrated flow. A test of a mock alone leaves the real connection unverified.

## Resume and finish

At a meaningful handoff or interruption, use the project's approved progress location or an in-chat checkpoint. Record the revision and local changes, decisions, completed checks and evidence, open risks, owners and next safe step. Omit secrets and user data. Do not require project tracking files. On resume, check the actual tree, task scope and external state before repeating work. Recheck evidence affected by changes.

For implementations, fixes and refactors, complete Development Delivery and Clean Code Review on the integrated result. Use existing workflows when available. Otherwise verify acceptance, boundaries and real outputs directly, then inspect the diff for regressions, errors and maintainability. Correct confirmed issues within scope and repeat affected checks and reviews. Report evidence, gaps and any pending decisions. Keep merge, deployment and availability distinct and within authorization.
