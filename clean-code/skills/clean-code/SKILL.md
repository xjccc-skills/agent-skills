---
name: clean-code
description: "Apply Clean Code and Refactoring principles to maintainability reviews and scoped readability refactors, or when the user requests either approach while implementing or fixing code. Use contract-aware checks and small, verified transformations."
---

# Clean Code: make the next change easier

Use Robert C. Martin's *Clean Code* (2008) to identify concrete maintenance costs
and Martin Fowler's *Refactoring*, second edition (2018), to make small, verified
transformations. This is a selective synthesis with original modern adaptations,
not universal numeric rules or a chapter summary. Favor language idioms and
established contracts.

## Select the pass

- **Implement:** keep the new path readable; put policy and effects at their owner.
- **Fix:** reproduce, correct the smallest failing boundary, and test regression
  when behavior warrants it.
- **Refactor:** record observable behavior and a baseline, change one seam at a
  time, and verify each intermediate step before continuing. Separate feature/
  defect changes from structural ones.
- **Review:** inspect and report concrete risks by impact; do not edit unless
  authorized. Separate correctness from maintenance or style suggestions.

Read project instructions, callers, tests and contracts. For changes to shared
abstractions, their use, or cross-module boundaries, identify applicable
repository-level contracts and checks enforcing them, even outside the diff,
before claiming compatibility. For each finding use
**signal → action → proof**: identify a specific cost/failure, choose the smallest
in-scope improvement (or recommendation), and verify it against relevant evidence.
Preserve behavior, errors, side effects and order, performance constraints, public
interfaces and formats unless explicitly changed.

## Narrow the review

Check the relevant touched path: meaningful names, focused functions, useful
comments, cohesive layout, predictable errors, module ownership, boundary
validation, tests and demonstrated duplication/temporal coupling. Don't impose
arbitrary limits, speculative layers or unrelated rewrites.

Read only the relevant references:

- [Principles and design decisions](references/principles.md): an uncertain design
  trade-off, name, function, boundary, module or test quality concern; use the matching row.
- [Refactoring workflow](references/refactoring.md): structural edits, preserving
  behavior or verifying equivalence. Reuse baseline tests at each step.
- [Decision examples](references/decision-examples.md): uncertain duplication,
  naming, public compatibility, absent values, code smells or abstractions.
- [Concurrency checks](references/concurrency.md): shared mutable state, overlapping
  work, locks or ordering dependencies only.

Inspect the final diff; run the smallest meaningful verification and applicable
project checks. Name tests that could not run and distinguish reported results
from proposed checks. Report the changed behavior/findings, shortest useful
location, failure mode, corrective step and evidence. If no actionable issue
remains, say so after checking relevant categories.
