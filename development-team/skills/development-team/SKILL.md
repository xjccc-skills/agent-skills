---
name: development-team
description: Coordinate an explicitly requested development team or independent responsibilities that benefit from parallel work. Assign owners, integrate changes and resume interrupted work.
---

# Development Team

Coordinate on request or when independently verifiable outcomes justify
the cost of a handoff. Otherwise work directly. Keep plans and reviews
read-only except for requested artifacts. Never invent workers or approvals.

## Assign by dependency

One coordinator confirms the goal, authorization, project requirements,
actual targets, entry points and consumers. Distinguish host and embedded
behavior. Choose only relevant [roles](references/roles.md) by the work
and available capabilities. Leave model selection to the host.

Agree on shared types, units, failure behavior and one concrete example
before dependent edits. Give each owner a scope, allowed paths, checks
and expected output. Assign one writer per path, including generated files
and migrations. Parallelize independent work. Serialize overlapping edits.
If delegation is unavailable, perform the checks directly and identify
self-review. Keep required independent checks pending until fulfilled.

## Integrate and adapt

Inspect actual files and receipts. For connected components check the
sender's output, the reader with a known-good payload and a fresh message
through both together. A passing round trip can hide offsetting errors.
Check exact conversions or the agreed tolerance. Exercise both arrival
orders for overlapping updates.

Return a mismatch to the first failing owner with the agreed example,
observed message and a contrasting case. When both ends pass separately,
inspect the connection before assigning further edits. Reopen another
owner in parallel only for an independent defect. After omissions split
independent edits into smaller batches. Retain verified edits separately
and rerun affected checks and integration.

On resume, reconcile the revision, scope, owners, dependencies and uncertain
effects before retrying. For incidents share safe identifiers, time and
version. Missing responses remain pending. After rollback restage a proposal
only against a matching baseline, recheck its endpoint in isolation, then
verify both ends and the joined result.

## Accept the integrated candidate

Give required independent reviewers the diff and relevant raw evidence
with sensitive details removed. Require project checks, Development Delivery
and Clean Code Review for changes. If a skill is unavailable, perform and
disclose equivalent checks of acceptance, contracts, errors and upkeep.
Fix authorized findings, repeat affected checks and reviews, and require
all passes. Report verdicts, evidence, gaps and any next owner once.
Require authorization for merge and deployment. Verify availability separately.
