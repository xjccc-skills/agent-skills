---
name: clean-code
description: Review code changes for behavioral regressions, broken contracts and concrete maintenance costs. Use for final Clean Code Review, behavior-preserving refactoring or explicit Clean Code requests.
---

# Clean Code

Follow project idioms. Keep reviews read-only. For authorized changes,
address a demonstrated failure or maintenance cost in the smallest useful
step. For a refactor, establish the baseline first and preserve behavior.

## Follow the change

Compare the actual diff and required deliverables with the request. Trace
a changed input through callers to a consumer. For a reversible mechanical
edit with no shared contract, state, permissions or external effects, check
usages, output and required project checks. Stop expanding the review when
these establish equivalence and no concrete risk remains.

For a behavior change, investigate the most consequential plausible failure
first. Expand along affected dependencies when evidence reveals a new risk.

- At a trust boundary, validate shape and meaning before using typed values.
  Check serialized types, units and error handling. Preserve untouched fields
  from the trusted source. Distinguish absence from valid zero or false.
- Isolate a condition with inputs that should differ in outcome. Check exact
  limits and neighbors, interacting conditions, and integer precision where
  relevant. Avoid inventing restrictions to fit one example.
- For shared state or overlapping work, establish ownership and a possible
  failure order before adding coordination. Check both arrival orders and
  the cost of synchronization. See [concurrency](references/concurrency.md).

## Decide and verify

Tie each finding to a trigger, observable consequence and smallest fix
or test. For maintenance concerns show what the next change would cost
before adding abstractions. Consult [principles](references/principles.md) or
[examples](references/decision-examples.md) for trade-offs and
[refactoring](references/refactoring.md) for uncertain equivalence.

After edits, recheck the failing case, earlier passes and the integrated
result. Preserve interfaces, formats, errors, effect order and performance
outside the agreed change. Compare individual checks to detect regressions
hidden by a higher total.

Report findings by impact and location with evidence. Separate introduced
defects, existing issues, missing deliverables and unverified risks from
optional improvements. If nothing actionable remains, state the coverage
and any gaps. Keep required project checks and independent reviews.
