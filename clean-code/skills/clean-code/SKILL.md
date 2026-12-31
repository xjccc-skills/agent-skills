---
name: clean-code
description: Review regressions, contracts and upkeep. Use for final Clean Code Review, refactoring or Clean Code requests.
---

# Clean Code

Review read-only, including local edits. On the same inputs, check
the original, each edit and the full diff against the contract. Trace
intermediate values, writes and rejection. Regressions require a prior
pass. Separate old defects, fixes and omissions.

Check uses and output for mechanical edits. Report trigger, location,
impact, smallest fix or test and gaps. Repair only if authorized.
For shared contracts, trace a real producer value through the consumer
and check each side against an independent example. Recheck prior passes,
integration and required reviews.

## Deeper checks

Trace divergence to consumers. Check external types, shape, units and
meaning. Distinguish absent, zero and false. Prove cost before refactoring.
Preserve unrelated work. Read relevant pages together in this session.
Reuse until scope or evidence changes.

- [Regressions](references/regressions.md) for disputed behavior
- [Concurrency](references/concurrency.md) for ownership, order and cost
- [Principles](references/principles.md) and [examples](references/decision-examples.md)
  for design, [refactoring](references/refactoring.md) for structural edits
