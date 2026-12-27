---
name: clean-code
description: Review regressions, contracts and maintenance costs. Use for final Clean Code Review, refactoring or explicit Clean Code requests.
---

# Clean Code

Keep reviews read-only. Compare deliverables and diff with the request.
For authorized edits show the failure or cost, then make the smallest
useful change in project style. Preserve unrelated behavior.

Trace the same valid input to the consumer before and after an edit.
Check each outcome against the contract. Require evidence of new harm.
Separate prior defects, omissions and optional cleanup. If the baseline
is unknown, name the missing check. For mechanical edits verify uses,
output and required checks.

Check rejected inputs and unintended writes. Validate external shape,
types, units and meaning. Distinguish absence,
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
