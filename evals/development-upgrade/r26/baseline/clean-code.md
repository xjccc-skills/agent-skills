---
name: clean-code
description: Review regressions, contracts and maintenance costs. Use for final Clean Code Review, refactoring or explicit Clean Code requests.
---

# Clean Code

Review read-only. Compare old and new with the contract on identical
inputs. Check local edits and side effects, including writes on rejection.
Verify external types, shape, units and meaning. Separate absent, zero
and false. Trace harm to consumers. Distinguish prior defects, omissions
and optional cleanup. Flag baseline gaps.

For mechanical edits verify uses, output and required checks. For active
risks read matching pages together in this session. Reuse until scope
or evidence changes.

- [Regressions](references/regressions.md) for disputed equivalence,
  prior defects or interacting edits
- [Concurrency](references/concurrency.md) for ownership, feasible order
  and cost before synchronization
- [Principles](references/principles.md) or [examples](references/decision-examples.md)
  for design disputes, [refactoring](references/refactoring.md) for structural edits

Report location, trigger, impact, smallest fix or test and coverage gaps.
Before authorized edits show failure or cost. Follow project style.
Minimize changes and preserve unrelated work. Recheck failure, prior
passes, integration, project checks and required independent reviews.
