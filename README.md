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

We gave the same model eight interface briefs, once without skills and once
with the full Design System 1.0 entry and on-demand access to its guides.
Two reviewers scored anonymous desktop and narrow screenshots. The skill
scored higher on four briefs and tied on four.

| D11 · eight paired prototypes | No skills | Design System 1.0 |
| :--- | ---: | ---: |
| Mean visual score | 9.19/10 | 9.50/10 |
| Interaction checks passed | 78/80 | 78/80 |
| Author tokens | 144,431 | 220,481 |

**Can you see how much rope is missing?** Both stocktake pages scored 9.5/10.
At 375 × 700, the third row fits on the right. On the left, its quantity
falls below the fold. We measured row positions after scoring.

| No skills | Design System 1.0 |
| :---: | :---: |
| ![Stocktake · No skills](evals/design-system/d11/stock-plain-narrow-start.png) | ![Stocktake · Design System 1.0](evals/design-system/d11/stock-skill-narrow-start.png) |

[Eight illustrated comparisons (中文)](evals/design-system/D11-results.md) ·
[Per-task data](evals/design-system/d11/results.csv) ·
[Offline viewer](evals/design-system/d11/index.html) (open locally with the image folder intact).
Each brief ran once per group. The extra 52.7% in author tokens and the small
visual gain are observations from this run.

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
