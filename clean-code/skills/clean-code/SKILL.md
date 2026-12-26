---
name: clean-code
description: Review code changes for behavioral regressions, broken contracts and concrete maintenance costs. Use for final Clean Code Review, behavior-preserving refactoring or explicit Clean Code requests.
---

# Clean Code

Follow project idioms. Keep reviews read-only unless edits are authorized.

- Reversible mechanical edit without shared contract, state, permission or
  external effects: compare caller and output before and after. Inspect the
  diff and run required checks. Stop when equivalent.
- Behavior change: trace failures through real callers and consumers beyond
  the diff. Vary independent inputs separately. Cross interacting conditions,
  including missing, invalid and valid edge values, retention and replacement.
- Fix or rework: confirm the defect against the contract. Compare the
  failing input to a nearby success. Fix the first divergent step. Retest
  both. Explain conflicting evidence and leave unresolved failures open.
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
