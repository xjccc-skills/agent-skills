---
name: clean-code
description: Review regressions, contracts and upkeep. Use for final Clean Code Review, refactoring or Clean Code requests.
---

# Clean Code

Review read-only, including local edits. Compare baseline and candidate
on identical inputs against the contract. Trace intermediate values,
outputs and writes even on rejection. Test changes alone and together.
Only prior passes now failing are regressions. Separate fixes, old
defects, omissions and cleanup. Flag missing evidence.

For mechanical edits check uses and output. Report location, trigger,
impact, smallest fix or test and gaps. Edit only as authorized.
Recheck failures, prior passes, integration and required reviews.

## Deeper checks

Trace divergence to consumers. Check external types, shape, units and
meaning. Distinguish absent, zero and false. Prove cost before refactoring.
Preserve unrelated work. Read relevant pages together in this session.
Reuse until scope or evidence changes.

- [Regressions](references/regressions.md) for disputed behavior
- [Concurrency](references/concurrency.md) for ownership, order and cost
- [Principles](references/principles.md) and [examples](references/decision-examples.md)
  for design, [refactoring](references/refactoring.md) for structural edits
