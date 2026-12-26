---
name: clean-code
description: Review code changes for behavioral regressions, broken contracts and concrete maintenance costs. Use for final Clean Code Review, behavior-preserving refactoring or explicit Clean Code requests.
---

# Clean Code

Apply the guidance to the requested artifact. Keep reviews read-only unless
edits are authorized. Follow the language idiom and project rules.

## Check the change

- Local, reversible mechanical edit with no shared contract, permission, state
  or external effect at risk: compare the caller and output before and after,
  inspect the exact diff and run required checks. Stop once equivalence holds.
- Behavior change: trace a plausible high-impact failure from input to the
  consumer. Pick a counterexample that fails on the old behavior. For shared
  contracts check every affected reader, writer and repository check, including
  those outside the diff. At external boundaries distinguish omitted values,
  valid edge values and invalid types before coercion or defaulting.
- Fix: reproduce or identify the missing observation. Correct the owning
  boundary. Check the counterexample, preserved behavior and error path.
  On feedback, compare the proposed revision with the failed one. If the
  failing path still returns the same wrong result, revise it before reporting.
- Refactor: establish a baseline, change one seam at a time and check each
  step. Preserve unrelated code, formats, interfaces, errors, effect order
  and performance constraints. Separate intentional behavior changes.

Use [refactoring](references/refactoring.md) for structural changes or uncertain
equivalence, [concurrency](references/concurrency.md) for ordering or overlap,
[principles](references/principles.md) or [examples](references/decision-examples.md)
for unresolved design questions.

## Review the final diff

Match required files against actual deliverables. Check that examples parse,
tests exercise the failure and assertions match the contract. Recheck changed
dependencies after fixes. Expand only for required scope or unresolved risk.

Group findings by cause and impact. Give location, trigger, consequence,
evidence and smallest correction. Separate regressions, existing or resolved
issues, missing artifacts and coverage gaps. For maintenance name the concrete
cost. State material limits, including unrun checks. A clean review can be brief.
