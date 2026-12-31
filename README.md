# agent-skills

[Agent Skills](https://agentskills.io) maintained by **xjccc-skills** for
**Claude Code** and **Codex**.

## Skills

| Plugin | Purpose |
| :----- | :------ |
| [**development-delivery**](development-delivery/) | Define acceptance criteria, implement scoped changes, review the result, and verify the final version before delivery. |
| [**clean-code**](clean-code/) | Apply Clean Code and Refactoring principles to maintainability reviews and scoped improvements that preserve behavior. |
| [**development-team**](development-team/) | Use seven independent roles or let the coordinator select roles based on the affected project targets. |
| [**design-system**](design-system/) | Plan screens, reuse project components and tokens, and maintain design decisions for web, mobile and desktop. |
| [**creative-director**](creative-director/) | Use [cinetic-native](creative-director/skills/cinetic-native/SKILL.md) for concepts, timed storyboards, production and review with [Leonxlnx’s Cinetic](creative-director/THIRD_PARTY_NOTICES.md). |

Development Delivery includes the shorter `deliver` entry. Use
`/development-delivery:deliver` in Claude Code or select
`development-delivery:deliver` in Codex. The original
`development-delivery:development-delivery` entry remains available. See the
[Development Delivery guide](development-delivery/) for standalone installation
and invocation details.

## Design System 1.0

[Design System](design-system/) helps an agent reuse project components, choose
guidance for the screen at hand and check what happens after a user acts.
It works on its own in Codex and Claude Code.

In a browser trial, we compared two prompts on a link cleaner and an ingredient
calculator. One added three excerpts from the skill to the original request.
The same model ran each prompt once per task. A check counted as a pass only
when it passed at both 390 and 1280 px.

| Check | Original prompt | With design guidance |
| :---- | --------------: | -------------------: |
| Keyboard focus reached the next action or field | 0/2 | 2/2 |
| Undo restored data and preserved other edits | 2/2 | 2/2 |
| Undo bar left the long form unobstructed | 0/1 | 1/1 |

The recipe form generated from the original prompt scored 10/10 in a visual
review of a short list.
With seven ingredients, its undo bar covered 41 px of an input on the narrow
screen. We found no overlap in the same test with the excerpts. Across both
tasks, mean visual scores were 9.5/10 for the original prompt and 9.0/10
with the excerpts.
See the [illustrated case study (中文)](evals/design-system/D10-results.md)
and [per-task data](evals/design-system/d10/results.csv). A third task lacked
complete results and is excluded from the comparison.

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
/plugin install design-system@xjccc-skills
/plugin install creative-director@xjccc-skills
```

### Codex

```bash
codex plugin marketplace add xjccc-skills/agent-skills
```

Install the plugins you need from the catalog. For example, run
`codex plugin add development-team@xjccc-skills` for the team roles.
For interface design, run `codex plugin add design-system@xjccc-skills`.
See the [design guide and examples](design-system/README.md).
For film projects, run `codex plugin add creative-director@xjccc-skills`
when the catalog includes this version. For a local checkout, see the
[installation and usage guide](creative-director/README.md#install-and-invoke)
or [中文使用指南](creative-director/README.zh-CN.md).
Creative Director 2.0 exposes only `creative-director:cinetic-native`.
Install the full plugin so the bundled Studio files and license stay together.
See [migration from earlier versions](creative-director/README.md#migration).
The [development guide](development-team/) covers individual development skills.

## Repository maintenance

Use the [D7 quick start](evals/design-system/D7.md) for independent comparisons
of the short entry, conditional guidance and two self-checks. The default D7
set contains twenty regression tasks and four product briefs. Two further
briefs are held out for a separate run. See the [D6 findings](evals/design-system/D6-results.md)
for the baseline and the [D6 quick start](evals/design-system/D6.md) for its earlier configuration.
Existing commands without a suite still run the five D3 tasks.
See the [D5 findings](evals/design-system/D5-results.md) before rescoring
saved answers offline. Rebuild a visual report from saved ratings with
`judge.py review`. The [design trials](evals/design-system/README.md)
produce paired scores and browser screenshots. Use the offline demo to
test the workflow, then score visual quality independently on anonymized images.
Use [judge.py](evals/design-system/judge.py) to get a separate visual
report from image-capable models. Preview generation and judging counts with `--dry-run`.
Only `bench.py run`, `bench.py resume` and `judge.py run` without a dry run
request inference. Codex image judging requires explicit remote opt-in.

For changes to the native adapter, run the [Cinetic evaluation cases](evals/cinetic-native/)
in fresh sessions. Keep reviewer notes and reference answers outside the plugin.

The root `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json`
catalogs point to each plugin directory. Each plugin contains both manifests,
a README, and one or more `skills/<skill-name>/SKILL.md` entries.

Keep plugin names, source paths, and versions consistent across the manifests
and catalog entries. Keep each skill's frontmatter `name` equal to its directory
name, and preserve existing entry points when adding shorter ones. CI validates
the catalogs, manifests, versions, source paths, and skill names.

## License

The repository's own code is licensed under [MIT](LICENSE).

Creative Director includes an unmodified copy of [Cinetic Studio v3](https://github.com/Leonxlnx/cinetic)
by **Leonxlnx** (MIT). xjccc-skills maintains the integration. See the
[third-party notice](creative-director/THIRD_PARTY_NOTICES.md) and
[upstream license](creative-director/vendor/cinetic-studio/LICENSE.txt).
