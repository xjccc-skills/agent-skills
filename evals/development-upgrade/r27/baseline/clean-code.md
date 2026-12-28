---
name: clean-code
description: Review regressions, contracts and upkeep. Use for final Clean Code Review, refactoring or Clean Code requests.
---

# Clean Code

Review read-only. Compare old and new to the contract on identical inputs.
Include local edits and side effects, even writes on rejection. Count only
newly failing outcomes as regressions. Trace consumer harm. Separate
fixes, prior defects, omissions and optional cleanup. Flag baseline gaps.
Check external types, shape, units and meaning. Distinguish absent, zero
and false.

For mechanical edits verify uses, output and required checks. Read needed
pages together in this session. Reuse until scope or evidence changes.

- [Regressions](references/regressions.md) for disputed equivalence,
  prior defects or interacting edits
- [Concurrency](references/concurrency.md) for ownership, feasible order
  and cost before synchronization
- [Principles](references/principles.md) or [examples](references/decision-examples.md)
  for design disputes, [refactoring](references/refactoring.md) for structural edits

Report location, trigger, impact, smallest fix or test and coverage gaps.
Show failure or cost before authorized edits. Minimize edits in project
style. Preserve unrelated work. Recheck failure, prior passes, integration,
project checks and required independent reviews.
