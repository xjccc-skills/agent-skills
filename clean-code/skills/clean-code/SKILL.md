---
name: clean-code
description: Review regressions, contracts and upkeep. Use for final Clean Code Review, refactoring or Clean Code requests.
---

# Clean Code

Review read-only, including local edits. Trace baseline, each edit
and combined changes on identical inputs. Check intermediate values,
writes and rejection against the contract. Only prior passes now
failing are regressions. Separate old defects, fixes and omissions.

For mechanical edits check uses and output. Report trigger, location,
impact, smallest fix or test and gaps. If authorized to repair,
recheck prior passes, integration and required reviews.

## Deeper checks

Trace divergence to consumers. Check external types, shape, units and
meaning. Distinguish absent, zero and false. Prove cost before refactoring.
Preserve unrelated work. Read relevant pages together in this session.
Reuse until scope or evidence changes.

- [Regressions](references/regressions.md) for disputed behavior
- [Concurrency](references/concurrency.md) for ownership, order and cost
- [Principles](references/principles.md) and [examples](references/decision-examples.md)
  for design, [refactoring](references/refactoring.md) for structural edits
