# clean-code

An [Agent Skill](https://agentskills.io) for reviewing regressions, shared contracts and maintenance costs, and for making scoped, behavior-preserving improvements.

It turns common guidance into a small decision loop: identify a concrete signal, make the smallest behavior-preserving change, and prove the result with focused verification. It covers names, function boundaries, comments, layout, errors, objects and modules, external boundaries, tests, and targeted refactoring.

The skill deliberately avoids universal line or parameter limits. Those are inspection signals whose meaning depends on the contract and the surrounding code.

It independently synthesizes Robert C. Martin's *Clean Code: A Handbook of Agile Software Craftsmanship* (Prentice Hall, 2008) and Martin Fowler's *Refactoring: Improving the Design of Existing Code*, second edition (2018, with Kent Beck). Clean Code helps identify a useful improvement; Refactoring guides small, verified steps that preserve observable behavior. Modern adaptations and original examples are identified explicitly. This is not a chapter-by-chapter summary of either book.

For a suspected regression, use [regression checks](skills/clean-code/references/regressions.md)
to compare the same supported input before and after the change. Load other
references only for risks that arise during review.

## Install

### Claude Code

```bash
/plugin marketplace add xjccc-skills/agent-skills
/plugin install clean-code@xjccc-skills
```

### Codex

```bash
codex plugin marketplace add xjccc-skills/agent-skills
```

Then install `clean-code` from the added catalog.

## Contents

- `skills/clean-code/SKILL.md` — the workflow and core checks.
- `skills/clean-code/references/principles.md` — the signal/action/proof matrix and decisions about commands, data abstraction, construction, and simple design.
- `skills/clean-code/references/decision-examples.md` — six original examples showing when to refactor and when to retain the existing design.
- `skills/clean-code/references/concurrency.md` — conditional guidance for shared state, atomic transitions, and ordering-dependent behavior.
- `skills/clean-code/references/refactoring.md` — the small-step workflow, technique selection, and an original example preserving effects through extraction and guard clauses.

## Usage

After installation, ask for the bounded change or review you want, for example:

- `Use $clean-code to refactor this export mapping while preserving its output contract.`
- `Use $clean-code and the Refactoring workflow to simplify this function in small verified steps, preserving outputs, errors, and side effects.`
- `Use $clean-code to review this job-claiming path, including whether concurrent callers can claim the same job. Report findings without editing.`

In a review, check the candidate for explicitly required deliverables. Report omissions separately from runtime defects and optional improvements. Keep the candidate unchanged unless edits are authorized.

Choose review depth from the behavior at risk. A local rename can stop after confirming equivalent usage, output and required checks. A one-line change to a shared state transition warrants checking the relevant execution orders. Compare individual outcomes after a fix so a higher pass count cannot hide an earlier success that now fails.

Load only the principle, example, refactoring or concurrency guidance that the touched contract requires. No runtime, API key, or external service is required to read the skill.

## License

MIT — see [`LICENSE`](../LICENSE).
