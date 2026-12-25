---
name: development-team
description: Coordinate an explicitly requested development team or independent responsibilities that benefit from parallel work. Assign owners, integrate changes and resume interrupted work.
---

# Development Team

Coordinate a team when requested. Otherwise keep a focused change and its tests
with one owner unless independently verifiable work justifies the cost of
handoffs and integration. In a single-owner plan, name the actual entry point
and the expected result for a representative input. For a conversion, check
both the value and its meaning at the consumer.

## Assign work

Use the request, project rules, current tree and active build to identify the
real targets, permitted writes and acceptance criteria. A dependency alone
does not establish a target. Plans and reviews stay read-only except for
requested artifacts. Carry permissions and limits into each assignment.

One coordinator owns integration. Before dependent edits, settle the shared
contract with examples of normal behavior and the relevant boundary, failure
or recovery. Independent investigation can proceed meanwhile. Assign one
writer per path including generated files, types and migrations. Serialize
overlaps. Give each participant only their goal, allowed paths, shared examples,
constraints and evidence to return.

Use matching roles when available, otherwise work from project rules.

| Responsibility | Optional skill | Result |
| --- | --- | --- |
| Shared contract | `feature-architect` | Examples, ownership, acceptance |
| Web/mini app | `frontend-builder` | Page behavior in target browser/host |
| Mobile/desktop | `client-builder` | Native targets' behavior |
| Service | `backend-builder` | Compatible behavior, durable effects |
| UI evidence | `ui-reviewer` | Observations by target/state |
| Integrated diff | `code-reviewer` | Prioritized findings and reproductions |
| Verification | `qa-verifier` | Readiness evidence and gaps |

For embedded pages, separate page behavior from host or bridge changes. Give a
shared implementation one owner and check each affected target. For incidents,
assign one owner per evidence boundary and share safe case IDs, time range and
version. Avoid duplicate requests and production operations.

## Integrate and finish

Reconcile handoffs with the current tree. Verify the agreed examples through
the real integrated path, including the result at the consumer. Reuse permitted
evidence that covers the same candidate, target and outcome. Run only required
or missing checks. A mock leaves the real connection unverified. Reconcile any
uncertain external write before considering an authorized retry. Give independent
reviewers the candidate and raw evidence without prescribing a verdict.

For every implementation, fix or refactor, complete Development Delivery and
Clean Code Review on the integrated candidate. If unavailable, disclose the
fallback, verify required deliverables, acceptance and actual outputs, and
inspect the final diff for correctness, contracts, errors, maintenance and scope.
Disclose self-review and retain required independent review. Fix authorized
findings and repeat affected checks and reviews. Require both reviews and
verification to pass. Report both conclusions, evidence and gaps once. Keep
merge, deployment and availability separate and within authorization.

At a useful handoff, record revision, edits, decisions, owners, evidence, risks
and next step in chat or an approved location. Omit secrets and personal data.
On resume check the tree, scope, external state and affected evidence.
