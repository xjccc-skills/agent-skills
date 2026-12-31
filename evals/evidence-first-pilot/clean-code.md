---
name: clean-code
description: "Apply Clean Code and Refactoring principles to maintainability reviews and scoped readability refactors, or when the user requests either approach while implementing or fixing code. Use contract-aware checks and small, verified transformations."
---

# Clean Code

Use Robert C. Martin's *Clean Code* (2008) and Martin Fowler's *Refactoring*,
second edition (2018), as judgment aids, not a checklist of universal rules.
Prefer idiomatic code that makes the next real change easier.

Start with the requested outcome, changed behavior and actual owning boundary.
Trace affected callers, contracts and tests far enough to establish the risk.
For changes to shared abstractions or cross-module boundaries, including their
consumers, identify applicable repository-level contracts and enforcing checks
even outside the diff before claiming compatibility.

Prioritize incorrect behavior, contract violations and demonstrated recurring
maintenance cost. A finding needs a concrete location, consequence, supporting
evidence and the smallest useful correction or verification. Distinguish
confirmed defects, conditional risks, test gaps and optional style suggestions;
report uncertainty rather than assuming. Do not search unrelated modules or
invent a finding to fill a category. Stop when material risks have evidence or
an explicit verification gap; a focused review may find no actionable issue.

Reviews stay read-only unless edits are authorized. For implementation or fixes,
keep policy and effects at their owner and reproduce defects before correcting
them. Refactor only to remove a demonstrated cost: establish a behavior baseline,
make small checkable changes, preserve interfaces, data, errors, side effects,
ordering and performance constraints unless the request changes them. Verify
each structural step and the final diff using relevant project checks. Separate
feature changes from structural ones and observed verification from proposed or
unrun checks.

Use a reference only when it helps resolve the actual uncertainty:
[design principles](references/principles.md),
[refactoring](references/refactoring.md),
[decision examples](references/decision-examples.md), or
[concurrency](references/concurrency.md) for competing operations/invariants.
