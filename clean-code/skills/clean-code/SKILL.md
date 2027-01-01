---
name: clean-code
description: Use for read-only patch reviews, compatibility checks, refactoring and final Clean Code Review. Validate raw examples against input constraints.
---

# Clean Code

If this entry is already in context, use it without reloading. A catalog
description alone does not include these checks.

Review read-only, including local edits. Compare the original, each edit
and the full diff against the contract on identical inputs, including rejection.
Separate fixes, existing defects and omissions. A regression needs a prior pass.

Check each counterexample against the input rules before transforming
it. Confirm it reaches the changed path. Trace values to public outputs
and writes, verifying mutation, identity or repeated conversions where
relevant. Give before/after results or label the risk unverified.
For possible mutation, check caller state and, if reuse is supported,
a second call with the same input. Distinguish snapshots from live references.

Check uses and output for mechanical edits. Report trigger, location,
impact, smallest fix or test and gaps. Repair only if authorized.
For shared contracts, trace a real producer value through the consumer
and check each side against an independent example. Recheck prior passes,
integration and required reviews.

## Deeper checks

Check external types, shape, units and meaning. Distinguish absent,
zero and false. Prove cost before refactoring. Preserve unrelated work.
Read only pages that address an open question in the review. Batch
those reads and reuse them until scope or evidence changes.

- [Regressions](references/regressions.md) for disputed, untested or interacting changes
- [Concurrency](references/concurrency.md) for shared state ownership, overlapping work or ordering hazards
- [Principles](references/principles.md) and [examples](references/decision-examples.md)
  for design tradeoffs, [refactoring](references/refactoring.md) for structural edits
