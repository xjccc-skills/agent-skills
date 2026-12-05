# development-delivery

One Agent Skill for development, verification, and release. Start at the requested phase. Choose the local change, readiness review, release, or live incident route. Each defines the minimum evidence and when to stop; do not add a pull request, CI, or a release unless the task calls for it. It works with local patches, hosted review, automated pipelines, or manual releases without assuming a language, framework, provider, or CI tool.

## Install and use

**Claude Code:** Add the `xjccc-skills/agent-skills` marketplace and install `development-delivery@xjccc-skills`. Run `/development-delivery:development-delivery` with your task.

**Codex:** Run `codex plugin marketplace add xjccc-skills/agent-skills`, install `development-delivery` from the catalog, and type `# development-delivery

One Agent Skill for development, verification, and release. Start at the requested phase. Choose the local change, readiness review, release, or live incident route. Each defines the minimum evidence and when to stop; do not add a pull request, CI, or a release unless the task calls for it. It works with local patches, hosted review, automated pipelines, or manual releases without assuming a language, framework, provider, or CI tool.

## Install and use

**Claude Code:** Add the `xjccc-skills/agent-skills` marketplace and install `development-delivery@xjccc-skills`. Run `/development-delivery:development-delivery` with your task.

**Codex:** Run `codex plugin marketplace add xjccc-skills/agent-skills`, install `development-delivery` from the catalog, and  and select `development-delivery:development-delivery` (the marketplace-installed skill name), or ask for the workflow in natural language. A standalone skill installation appears as `development-delivery`.

Example task: “Check whether this change is ready to merge. Report blockers without making changes.”

The [skill](skills/development-delivery/SKILL.md) and [record template](skills/development-delivery/references/delivery-record.md) default to English. [Simplified Chinese workflow](skills/development-delivery/references/workflow.zh-CN.md) and [Chinese record template](skills/development-delivery/references/delivery-record.zh-CN.md) are optional references for the same skill. No extra runtime or API key is needed. The skill does not itself authorize external writes or releases.

MIT — see [LICENSE](../LICENSE).
