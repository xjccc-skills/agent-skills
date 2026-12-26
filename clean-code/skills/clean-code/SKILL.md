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

## Patch review

Trace public values through the real consumer. Keep zero, false and missing
distinct. Reject a change that loses a passing case. Recheck the joined path.

## Boundary review

Distinguish zero, false and absence. Keep integer calculations exact.
Check both sides of each limit and the public result.

## Domain checks

Test both sides of a limit. Preserve zero and missing values.
Use exact integer operations for counts. Avoid invented caps or defaults.

## Exact edges

Check exact multiples and both neighbors. Scale integers before rounding
when safe. Distinguish missing, zero and equality. Preserve the input range.

## Independent failures

Separate missing, zero and negative inputs before applying defaults.
Check equality and combined conditions. Use exact integer arithmetic.

## Distinguishing cases

Compare inputs that differ in one condition. Check the exact threshold
and its neighbor. Preserve zero separately from missing input.

## Repair checks

Keep passing boundaries. Check null, zero and exact integer arithmetic.
Fix the first failing operation before changing callers.

## Repair

Locate the first divergence. Flip one condition to show when the
output must change. Preserve unrelated fields and working paths.
Retest both cases. Compare by stable check ID, including earlier successes.
Reject any regression even if the total improves. Keep the last verified
candidate until a better one passes. Do not count a no-op as a fix.

## Review

For refactoring establish a baseline. Preserve formats, errors, interfaces,
effect order and performance. Read [refactoring](references/refactoring.md)
for uncertain equivalence and [concurrency](references/concurrency.md) for overlap.

Review the actual tested diff with current evidence. Report concrete
regressions and maintenance costs by location, trigger, impact and smallest
fix. Separate existing issues, resolved findings and gaps. For unresolved
choices see [principles](references/principles.md) or [examples](references/decision-examples.md).
