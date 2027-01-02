---
name: clean-code
description: Check patches and refactors for regressions. Use for read-only reviews and final Clean Code Review.
---

# Clean Code

Use this full entry without reloading it. A catalog description alone
lacks these checks.

Review read-only, including local edits. Preserve unrelated work.
Repair only if authorized. Mechanical edits need use and output checks.

Compare original, edits and full diff to the contract on identical
inputs. Validate counterexamples before conversion and confirm the
changed path runs. Trace intermediate values, writes and rejection.
For mutation check caller state, identity, snapshots vs live references
and a second call on the same input when supported.

Trace shared data end to end. Test both sides against independent
contract examples. Check types, units, shape, meaning, absence, zero
and false. Separate regressions (prior pass), fixes, old defects and
omissions. Give trigger, location, before/after impact, minimal test
or fix and gaps. Label unverified risks. Recheck prior passes,
integration and reviews.

## Open questions

Use this entry alone when it resolves the review. Batch only pages
needed for open questions. Reuse until scope or evidence changes.

- [Regressions](references/regressions.md) for disputes, gaps or interactions
- [Concurrency](references/concurrency.md) for ownership, overlap or ordering
- [Principles](references/principles.md) and [examples](references/decision-examples.md) for design
- [Refactoring](references/refactoring.md) for structural edits after proving cost
