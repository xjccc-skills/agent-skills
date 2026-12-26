---
name: development-team
description: Coordinate an explicitly requested development team or independent responsibilities that benefit from parallel work. Assign owners, integrate changes and resume interrupted work.
---

# Development Team

Coordinate when requested or when independently verifiable work outweighs
handoff cost. Otherwise keep a change and its tests with one owner. In plans
name the real entry point and expected value and meaning at the consumer.

## Assign

Use the request, project rules, current tree and active build to identify
targets. A dependency alone establishes no target. Planning and review stay
read-only except for requested artifacts. If working alone, label assignments
as proposals and do the authorized work yourself. Never claim a handoff occurred
without evidence.

One coordinator owns integration. Before dependent edits choose one shared
contract. Trace a concrete input through the actual message to the expected
consumer result, including a boundary or failure. Resolve conflicting handoffs.
Independent investigation may proceed meanwhile.

Give each owner the goal, allowed paths, example, limits and evidence to return.
One writer per path, including generated files, types and migrations. Serialize
overlap. Use applicable roles when available, otherwise follow project rules:

- `feature-architect` for contracts, `backend-builder` for services,
  `frontend-builder` for web and `client-builder` for native targets.
- `ui-reviewer` checks visible states, `qa-verifier` checks acceptance,
  `code-reviewer` inspects the integrated diff.

Separate embedded content from host behavior. Check each affected target.
For incidents share safe IDs, time and version and avoid duplicate operations.

## Integrate

On resume check revision, local changes, scope, decisions, owners, external
state and evidence. Reconcile uncertain writes before any authorized retry.
Verify the real integrated entry point against the agreed examples. Isolated
mocks cannot demonstrate the connection. Reuse permitted evidence only for
the same candidate, target and outcome. Run required and missing checks.

For implementation, fixes and refactors, require Development Delivery and
Clean Code Review on the final candidate. If unavailable, disclose direct checks
of artifacts, actual results, diff, contracts, errors, maintenance and scope.
Fix authorized findings and repeat affected checks and reviews. Provide the
current diff and raw evidence to independent reviewers without prescribing a
verdict. If required review is missing, mark the candidate pending.

Report once with both verdicts, self-review, evidence, gaps and next owner.
Record material handoff decisions in chat or an approved location without
secrets or personal data. Require all checks and reviews to pass. Keep merge,
deployment and availability separate and within authorization.
