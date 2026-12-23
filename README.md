# agent-skills

[Agent Skills](https://agentskills.io) maintained by **xjccc-skills** for
**Claude Code** and **Codex**.

## Skills

| Plugin | Purpose |
| :----- | :------ |
| [**development-delivery**](development-delivery/) | Define acceptance criteria, implement scoped changes, review the result, and verify the final version before delivery. |
| [**clean-code**](clean-code/) | Apply Clean Code and Refactoring principles to maintainability reviews and scoped improvements that preserve behavior. |
| [**development-team**](development-team/) | Use seven independent roles or let the coordinator select roles based on the affected project targets. |
| [**creative-director**](creative-director/) | Direct a photo story across albums, plan timed motion and sound, inspect a cut with playback evidence, or explicitly select pinned native Cinetic. |

Development Delivery includes the shorter `deliver` entry. Use
`/development-delivery:deliver` in Claude Code or select
`development-delivery:deliver` in Codex. The original
`development-delivery:development-delivery` entry remains available. See the
[Development Delivery guide](development-delivery/) for standalone installation
and invocation details.

## Global development policy

For every implementation, bug fix, or refactor, run Development Delivery and
Clean Code Review, fix review findings within the authorized scope, and verify
the final version before delivery.

Keep the complete workflow in the skill. Keep project architecture, permissions,
validation commands, and acceptance scenarios in the project's instructions.

## Install

### Claude Code

```bash
/plugin marketplace add xjccc-skills/agent-skills
/plugin install development-delivery@xjccc-skills
/plugin install clean-code@xjccc-skills
/plugin install development-team@xjccc-skills
/plugin install creative-director@xjccc-skills
```

### Codex

```bash
codex plugin marketplace add xjccc-skills/agent-skills
```

Install the plugins you need from the catalog. For example, run
`codex plugin add development-team@xjccc-skills` for the team roles.
For film projects, run `codex plugin add creative-director@xjccc-skills`.
The [development](development-team/) and [film](creative-director/) guides
also cover installing an individual skill.

## Repository maintenance

The root `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json`
catalogs point to each plugin directory. Each plugin contains both manifests,
a README, and one or more `skills/<skill-name>/SKILL.md` entries.

Keep plugin names, source paths, and versions consistent across the manifests
and catalog entries. Keep each skill's frontmatter `name` equal to its directory
name, and preserve existing entry points when adding shorter ones. CI validates
the catalogs, manifests, versions, source paths, and skill names.

## License

MIT — see [LICENSE](LICENSE).
