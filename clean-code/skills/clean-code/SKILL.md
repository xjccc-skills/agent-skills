---
name: clean-code
description: Review code changes for behavioral regressions, broken contracts and concrete maintenance costs. Use for final Clean Code Review, behavior-preserving refactoring or explicit Clean Code requests.
---

# Clean Code

Apply Martin's *Clean Code* and Fowler's *Refactoring* where they reduce a
specific cost. Follow the language idiom and project contracts.

## Review the candidate

Review stays read-only unless edits are authorized. Inspect the final diff and
explicitly required deliverables. Use existing project evidence to check the
changed behavior, error handling, ownership, maintenance cost and scope.
For a local mechanical edit with no shared contract, permission, state or
external effect at risk, inspect the affected call sites, output and required
checks. If these confirm equivalence, skip optional references and stop.

For behavior changes, trace the highest-impact plausible failure from caller to
observable result. Check a boundary that distinguishes the intended behavior
from a plausible regression.

For changes to a shared abstraction, its use or a cross-module boundary,
check affected consumers and applicable repository rules and tests that
enforce compatibility, including those outside the diff.

On re-review, inspect what changed since the last review and what depends on
it. Reuse applicable results when permitted. Expand only for required scope,
new evidence or an unresolved risk that could change the verdict.

## When editing

Keep policy and effects with their owner. For a fix, reproduce the defect or
identify the missing observation. Correct the failing boundary and check the
regression. For a refactor, establish a behavioral baseline, change one seam at
a time and verify each step. Separate structural and intentional behavior changes.
Preserve interfaces, formats, errors, effect order and performance constraints
unless explicitly changed. Run focused verification and applicable project checks.

Use [refactoring](references/refactoring.md) to plan a structural transformation
or resolve uncertainty about equivalence,
[concurrency](references/concurrency.md) for overlapping work or ordering, and
[principles](references/principles.md) or [examples](references/decision-examples.md)
for an open design question.

## Report findings

Use **signal → action → proof**. Group symptoms by cause and order by impact.
Give the location, trigger, consequence, smallest useful correction or check,
and supporting evidence. For maintenance, explain which change or diagnosis
becomes harder. Separate defects, missing deliverables, test gaps and preferences.
Distinguish new, pre-existing and resolved issues when the base is available.
Label uncertainty and unrun checks. A clean review can simply state the scope,
verdict and material limits.
