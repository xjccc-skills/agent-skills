---
name: clean-code
description: Review regressions, contracts and maintenance costs. Use for final Clean Code Review, refactoring or explicit Clean Code requests.
---

# Clean Code

Review read-only against the request. Before authorized edits show
the failure or cost. Make the smallest useful change in project style.
Preserve unrelated work.

Trace one valid input before and after the edit through its consumer.
Check both outcomes against the contract. Distinguish new harm from
prior defects, omissions and cleanup. Flag an unknown baseline.
For mechanical edits verify uses, output and required checks.

Check rejection paths for unintended writes. Verify external types,
shape, units and meaning. Distinguish absence, zero and false.
Check local edits directly. Read a page once in this session only
if it changes the check.

- Use [regression checks](references/regressions.md) for disputed
  equivalence, prior defects or interacting edits.
- Before adding synchronization, verify ownership, feasible order and
  cost with [concurrency checks](references/concurrency.md).
- For design trade-offs use [principles](references/principles.md) or
  [examples](references/decision-examples.md). For structural edits use
  [refactoring](references/refactoring.md).

Report location, trigger, impact and smallest fix or test. State coverage
and gaps. After edits recheck the failure, each prior pass and integration.
Preserve required project checks and independent reviews.
