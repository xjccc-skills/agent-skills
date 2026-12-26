---
name: clean-code
description: Review code changes for behavioral regressions, broken contracts and concrete maintenance costs. Use for final Clean Code Review, behavior-preserving refactoring or explicit Clean Code requests.
---

# Clean Code

Follow project idioms. Review read-only unless edits are authorized.

- Mechanical, reversible, no shared contract, state, permissions or external
  effects: compare caller and output, inspect diff, run required checks.

## Behavior

Trace real callers and readers beyond the diff. Vary independent
inputs separately with joint controls. Cross interacting conditions.
Keep unchanged fields outside the edit. Copy values from the trusted source.
Compare serialized types, null and zero with the old contract.
Check shape and meaning independently, including missing and invalid inputs.

## Repair

Locate the first divergence. Flip one condition to show when the
output must change. Preserve unrelated fields and working paths.
Retest both cases. Compare outputs on the same inputs. A cosmetic edit
with identical failures is no progress. Keep unresolved failures open.

## Review

For refactoring establish a baseline. Preserve formats, errors, interfaces,
effect order and performance. Read [refactoring](references/refactoring.md)
for uncertain equivalence and [concurrency](references/concurrency.md) for overlap.

Review the actual tested diff with current evidence. Report concrete
regressions and maintenance costs by location, trigger, impact and smallest
fix. Separate existing issues, resolved findings and gaps. For unresolved
choices see [principles](references/principles.md) or [examples](references/decision-examples.md).
