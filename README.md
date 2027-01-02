# agent-skills

[Agent Skills](https://agentskills.io) maintained by **xjccc-skills** for
**Claude Code** and **Codex**.

## Skills

| Plugin | Purpose |
| :----- | :------ |
| [**development-delivery**](development-delivery/) | Define acceptance criteria, implement scoped changes, review the result, and verify the final version before delivery. |
| [**clean-code**](clean-code/) | Review regressions, shared contracts and maintenance costs. Refactor in small, verified steps. |
| [**development-team**](development-team/) | Use seven independent roles or let the coordinator select roles based on the affected project targets. |
| [**design-system**](design-system/) | Plan screens, reuse project components and tokens, and maintain design decisions for web, mobile and desktop. |
| [**creative-director**](creative-director/) | Use [cinetic-native](creative-director/skills/cinetic-native/SKILL.md) for concepts, timed storyboards, production and review with [Leonxlnx’s Cinetic](creative-director/THIRD_PARTY_NOTICES.md). |

Development Delivery includes the shorter `deliver` entry. Use
`/development-delivery:deliver` in Claude Code or select
`development-delivery:deliver` in Codex. The original
`development-delivery:development-delivery` entry remains available. See the
[Development Delivery guide](development-delivery/) for standalone installation
and invocation details.

## Development skills

[R54–R55 八个型号的质量与用量对照](evals/development-upgrade/r55/README.md) · [160 条逐题记录](evals/development-upgrade/r55/trials.csv)

Across 64 matched trials, R55 retained all 62 previous passes and added one.
Total tokens fell 11.70% with on-demand loading and 26.43% with explicit
invocation. Both modes still used more tokens than the no-plugin control.

[三套入口的加载与成本](evals/development-upgrade/r50/README.md) · [并行交接](evals/development-upgrade/r51/README.md) · [重复读取](evals/development-upgrade/r52/README.md) · [多文件修复与格式失败](evals/development-upgrade/r53/README.md)

For machine-readable deliverables, validate the entire response before
applying changes. In the R53 exercise, naming all three skills sometimes
produced extra text before the requested JSON. A format correction succeeded.

[三组都答对了 23 份，为什么还要改开发 Skills？](evals/development-upgrade/r45/README.md) · [72 份逐卷数据](evals/development-upgrade/r45/trials.csv)

On 12 tasks repeated twice, all three setups passed 23 of 24 trials.
The optimized guides used 13.36% fewer tokens than the full main entries
and 8.03% more than the same tasks without skills.

<details>
<summary>Earlier development experiments</summary>

[R37 同首稿工程修复与隐藏测试](evals/development-upgrade/r37/README.md)

[R36 Mac 实测和四份异常答卷诊断](evals/development-upgrade/r37/history/README.md)

[R36 三轮稳定性与首证复核](evals/development-upgrade/r36/README.md)

[R35 Mac 实测和六份错卷诊断](evals/development-upgrade/r36/history/README.md)

[R35 连续空白段与显式转义对照](evals/development-upgrade/r35/README.md)

[R34 Mac 实测和三份错卷诊断](evals/development-upgrade/r35/history/README.md)

[R34 尾空格对照、单开输出与自动脱敏](evals/development-upgrade/r34/README.md)

[R33 Mac 实测与四处误报](evals/development-upgrade/r34/history/README.md)

[R33 双题重复盲测与逐样本诊断](evals/development-upgrade/r33/README.md)

[R32 Mac 实测和两份错值](evals/development-upgrade/r33/history/README.md)

[R32 保留原卷，续测剩余 17 份](evals/development-upgrade/r32/README.md)

[R31 Mac 实测与独立补判](evals/development-upgrade/r32/history/README.md)

[R31 预检、20 份逐题复测和 Mac 一键包](evals/development-upgrade/r31/README.md)

[R30 实测与异常诊断](evals/development-upgrade/r31/history/README.md)

[R30 官方 GPT 盲测与自动评分](evals/development-upgrade/r30/README.md)
Use the signed-in Codex catalog and start with 24 first attempts per model. Local weights are optional.
[R29 实测与审查](evals/development-upgrade/r30/history/README.md)

[R29 本地全模型盲测与自动评分](evals/development-upgrade/r29/README.md)
compares public prompts, frozen R27 and R28 guides, and the working tree.
Run `python3 -B evals/development-upgrade/r29/r29.py budget --offline --profile all`
to preview the per-model workload. See the [R28 measurements and review](evals/development-upgrade/r29/history/README.md).

[R28 本地快速复核与三组盲测](evals/development-upgrade/r28/README.md)
compares frozen R27 and current guides across 114 retests, 24 new questions,
144 reading scenarios and a 24-task contribution study.
See the [R27 measurements](evals/development-upgrade/r28/R27-RESULTS.md)
and [review](evals/development-upgrade/r28/R27-REVIEW.md).

[R27 四级单会话加载与本地盲测](evals/development-upgrade/r27/README.md)
covers 78 regression tasks, 24 new cases, 12 isolated engineering tasks,
72 guide selection scenarios and a separate contribution study.
See the [R26 results and offline regrade](evals/development-upgrade/r27/R26-RESULTS.md).

[R26 单会话盲测和快速复核](evals/development-upgrade/r26/README.md)
covers 54 regression tasks, 24 new tasks, 48 guide selection scenarios
and a separate study of each skill's contribution. See the
[R25 results and offline regrade](evals/development-upgrade/r26/R25-RESULTS.md).

[R25 单会话读页验证与开发盲测](evals/development-upgrade/r25/README.md)
covers 30 regression tasks, [24 new tasks](evals/development-upgrade/r25/cases/),
a separate tool preflight and a leave-one-skill-out study.
See the [R24 results and patch verification](evals/development-upgrade/r25/R24-RESULTS.md).

[R24 单会话按需加载与三组盲测](evals/development-upgrade/r24/README.md)
compares fixed and in-session loading across six regression tasks and
[24 new tasks](evals/development-upgrade/r24/cases/) with `--suite all --both`.
The [R23 单型号实测](evals/development-upgrade/r24/R23-RESULTS.md)
and its verified local patch are documented separately.

[R23 按需加载与三组盲测](evals/development-upgrade/r23/README.md)
runs the six tasks from the [R22 官方九型号实测](evals/development-upgrade/r23/R22-OFFICIAL.md)
with both preselected and model-selected material using `--suite retest --both`.
See the [R22 试跑复核](evals/development-upgrade/r23/R22-REVIEW.md)
and [R21 实测与离线复核](evals/development-upgrade/r21/results/REPORT.md)
for historical evidence.

</details>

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
Clean Code Review. Fix confirmed findings within scope and repeat affected
checks and reviews on the final candidate. Scale the investigation to the risk.
For a local, reversible mechanical edit that leaves shared contracts, permissions,
state and external effects unchanged, verify the affected entry point, output
and diff directly.

For read-only work, choose Clean Code for regression or contract reviews and
Development Delivery for readiness decisions. Coordinate a team when requested
or when independent work justifies the cost of handoffs and integration.

Keep the complete workflow in the skill. Keep project architecture, permissions,
validation commands, and acceptance scenarios in the project's instructions.

## Install

Already installed the development plugins? See the [upgrade guide and optional
global rules / 已安装用户升级与配置](UPGRADING.md) for Codex, Claude Code and
standalone skills. [Local upgrade checks and model results](evals/development-upgrade/README.md)
cover the candidate versions.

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
the catalogs, manifests, versions, source paths, skill names, nonempty descriptions
and instruction bodies, packaged local references, and explicit-only `deliver` configuration for both hosts. The checks are static;
actual host invocation still requires runtime verification.

For a quick cross-model comparison, give each fresh chat only the
[standalone coding task](evals/development-upgrade/r19/TRY.md).
The [moderator guide](evals/development-upgrade/r19/GUIDE.md) covers grading,
local Ollama batches and separate multi-turn trials.

For reusable complex development, release-review and creative evaluation cases,
see [Complex task evaluations](evals/complex-tasks/). The offline suite validates
the scenario catalog and scoring protocol; model comparisons require separate
controlled trials with evidence. CI does not call a model.

[Executable task fixtures](evals/executable-tasks/) provide isolated starter
projects and withheld regression tests for concrete failure paths. The [local
three-arm measurement guide](evals/executable-tasks/TELEMETRY.md) prepares
matched no-guide/full/lean trials and collects host-reported Codex token usage
without calling a model. CI checks known starters and reference fixes, not
arbitrary model submissions.

[Workflow evaluation v3](evals/workflow-tasks/) adds cross-module fixtures,
independent review and maintenance, balanced multi-model cohorts, and a local
operator guide. Its offline checks verify curated fixtures and collection tooling;
model effectiveness still requires isolated prospective trials.

[Workflow evaluation v4](evals/workflow-v4/) adds two distinct multi-module
lifecycle/migration projects, seeded and clean reviewer controls, and a local
opt-in candidate regression mutation assessment. It freezes a separate protocol
and keeps prior v2/v3 evidence unchanged; CI runs only curated fixtures.

[Workflow evaluation v5](evals/workflow-v5/) separates Development Delivery
readiness evidence, independent Clean Code review, and resource-matched real team
coordination. The offline fixtures and receipt tools are not model results.

[Workflow evaluation v5.1](evals/workflow-v5.1/) distinguishes existing evidence from missing regression-test proposals, preserving each finding and prior V5 results.

[Real repository exploratory comparisons (2026-12-25)](evals/real-repository-pilot/2026-12-25.md)
record separate blinded comparisons of Clean Code, Development Delivery and
Development Team, measured resource use, positive and negative results, and
limitations. These pilots are not formal or pooled effectiveness claims.

[Evidence-first lightweight pilot](evals/evidence-first-pilot/README.md) contains
non-installable CC/DD trial guidance and a separate executable delivery fixture.
Its initial [quality smoke](evals/evidence-first-pilot/SMOKE.md) is exploratory,
not measured token evidence; production skills and prior studies remain unchanged.

## License

The repository's own code is licensed under [MIT](LICENSE).

Creative Director includes an unmodified copy of [Cinetic Studio v3](https://github.com/Leonxlnx/cinetic)
by **Leonxlnx** (MIT). xjccc-skills maintains the integration. See the
[third-party notice](creative-director/THIRD_PARTY_NOTICES.md) and
[upstream license](creative-director/vendor/cinetic-studio/LICENSE.txt).
