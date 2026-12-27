---
name: clean-code
description: Review code changes for behavioral regressions, broken contracts and concrete maintenance costs. Use for final Clean Code Review, behavior-preserving refactoring or explicit Clean Code requests.
---

# Clean Code

Keep reviews read-only. For an authorized improvement, establish the
baseline, show a failure or concrete maintenance cost and take the smallest
useful step consistent with project idioms. Preserve unrelated behavior.

## Trace the change

Compare the diff and deliverables with the request. Follow the affected
input to a consumer. For a mechanical edit, stop after checking usages,
output and required project checks if equivalence is clear.

For a suspected regression, establish what the old code actually did,
what the edit changes on the same valid input and what the contract requires.
Only report a new defect with evidence of new harm. An unchanged violation
belongs under existing issues. Separate omissions and optional cleanup.
If the baseline is unknown, identify the missing check.

## Expand only where needed

- For disputed equivalence, existing failures or interacting edits, use [regression checks](references/regressions.md).
- At a trust boundary validate shape, type, units and meaning before use.
  Preserve untouched values and distinguish absence from zero or false.
- For overlapping work, establish ownership, feasible order and cost
  before adding synchronization. Use [concurrency](references/concurrency.md).
- For design trade-offs choose [principles](references/principles.md) or
  [examples](references/decision-examples.md). For a planned structural
  change use [refactoring](references/refactoring.md).

Report impact, location, trigger, consequence and smallest fix or test.
If no actionable defect remains, state coverage and gaps. After edits,
check the failure, previous passes and integrated result. Compare individual
outcomes. Preserve required project checks and independent reviews.
