# development-delivery

One Agent Skill for development, verification, and release. Start at the requested phase. It works with local patches, hosted review, automated pipelines, or manual releases without assuming a language, framework, provider, or CI tool.

## Install

Claude Code: add the `xjccc-skills/agent-skills` marketplace and install `development-delivery@xjccc-skills`.

Codex: run `codex plugin marketplace add xjccc-skills/agent-skills`, then install `development-delivery` from the catalog.

## Use

- `用 $development-delivery 修这个问题，验证后更新现有草稿。`
- `用 $development-delivery 检查是否可合并，只核查，不执行。`
- `用 $development-delivery 核验已分发版本，不把构建成功当作已上线。`

See [the skill](skills/development-delivery/SKILL.md) and [record template](skills/development-delivery/references/delivery-record.md). No extra runtime or API key is needed. The skill does not itself authorize external writes or release.

MIT — see [LICENSE](../LICENSE).
