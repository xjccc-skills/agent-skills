---
name: clean-code
description: Review code changes for behavioral regressions, broken contracts and concrete maintenance costs. Use for final Clean Code Review, behavior-preserving refactoring or explicit Clean Code requests.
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

## Set the review boundary

Start with the most consequential plausible failure in scope. Trace a changed
path from its caller to the observable result. Use a focused counterexample
when it can distinguish a defect from expected behavior. Compare against the
base and prior findings where available. Distinguish new regressions, existing
issues and resolved findings. Flag uncertain attribution.

Beyond the required scope and contract checks, follow a lead when a specific
failure, compatibility question or maintenance cost could change the verdict.
Stop expanding when further checks would repeat existing evidence or the
remaining evidence is unavailable within scope. Name any material gaps.

For maintenance findings, show which change or diagnosis becomes harder and
why. A concrete cost can be clear before it recurs. Avoid speculative layers,
arbitrary limits and unrelated rewrites.

Read only the relevant references:

- [Principles and design decisions](references/principles.md): an uncertain design
  trade-off, name, function, boundary, module or test quality concern; use the matching row.
- [Refactoring workflow](references/refactoring.md): structural edits, preserving
  behavior or verifying equivalence. Reuse baseline tests at each step.
- [Decision examples](references/decision-examples.md): uncertain duplication,
  naming, public compatibility, absent values, code smells or abstractions.
- [Concurrency checks](references/concurrency.md): shared mutable state, overlapping
  work, locks or ordering dependencies only.

## Close the review

Inspect the final diff and check the actual candidate for deliverables explicitly
required in scope. Report missing deliverables separately from runtime defects,
coverage gaps and optional improvements. For edits, run focused verification
and applicable project checks. In a read-only review, use permitted, non-mutating
checks. Distinguish observed results from proposed or unrun checks.

Group symptoms by root cause, keeping independent failures distinct. Give the
location, trigger, consequence, evidence and smallest useful fix or test. Label
conditional risks. If nothing warrants action, state the scope checked and any
limits.
