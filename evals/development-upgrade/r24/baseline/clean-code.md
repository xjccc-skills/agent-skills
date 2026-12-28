---
name: clean-code
description: Review regressions, contracts and maintenance costs. Use for final Clean Code Review, refactoring or explicit Clean Code requests.
---

# Clean Code

Keep reviews read-only. Compare deliverables and diff with the request.
For authorized edits show the failure or cost, then make the smallest
useful change in project style. Preserve unrelated behavior.

Compare both versions with the contract using identical inputs.
Include required rejections and side effects. Trace new harm to the
consumer. Separate prior defects, omissions and optional cleanup.
Name baseline gaps. For mechanical edits verify uses, output and
required checks.

Validate external shape, types, units and meaning. Distinguish absence,
zero and false. Open only pages needed for the current check.

- Use [regression checks](references/regressions.md) to test equivalence
  or isolate new harm from prior defects and interacting edits.
- Before adding synchronization, verify ownership, feasible order and
  cost with [concurrency checks](references/concurrency.md).
- For design trade-offs use [principles](references/principles.md) or
  [examples](references/decision-examples.md). For structural edits use
  [refactoring](references/refactoring.md).

Report location, trigger, impact and smallest fix or test. State coverage
and gaps. After edits recheck the failure, each prior pass and integration.
Preserve required project checks and independent reviews.
