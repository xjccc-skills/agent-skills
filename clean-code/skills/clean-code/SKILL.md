---
name: clean-code
description: Review code changes for behavioral regressions, broken contracts and concrete maintenance costs. Use for final Clean Code Review, behavior-preserving refactoring or explicit Clean Code requests.
---

# Clean Code

Follow project idioms. Keep reviews read-only unless edits are authorized.

- Reversible mechanical edit without shared contract, state, permission or
  external effects: compare caller and output before and after. Inspect the
  diff and run required checks. Stop when equivalent.
- Behavior change: trace a consequential counterexample through the public
  entry point to each affected reader and writer. Include checks outside the
  diff. Cross each changed branch with missing, valid boundary and invalid
  inputs. Exercise both keeping the previous value and accepting a new one.
- Fix or rework: preserve the failing input and expected observation from
  the contract. Confirm the old assertion fails for the defect, not setup.
  Fix its owner. Require the same case and a neighboring valid case to pass
  on the revision. Keep unresolved failures open, explaining contrary evidence.
- Refactor: baseline first. Check one seam at a time, preserving formats,
  interfaces, errors, effect order, performance and unrelated work.

Read [refactoring](references/refactoring.md) for uncertain equivalence,
[concurrency](references/concurrency.md) for overlap, [principles](references/principles.md)
or [examples](references/decision-examples.md) for unresolved design decisions.

Review the actual tested diff, examples, tests and affected consumers.
A changed dependency needs current evidence. Report findings by cause with
location, trigger, impact, evidence and smallest correction. Separate new,
existing and resolved issues from missing coverage or artifacts. Name concrete
maintenance costs and unrun checks. Keep clean reviews brief.
