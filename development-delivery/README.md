# development-delivery

One Agent Skill for development, verification, and release. Define the goal,
context, deliverable, boundaries, and verification method, then choose the local
change, readiness review, release, or live incident route. Follow the requested
phase and authorization; a readiness review can remain read-only.

Every implementation, bug fix, and refactor requires **Development Delivery** and
**Clean Code Review** before handoff. Fix review findings within the authorized
scope, verify the final version, and report the evidence. The workflow works with
local patches, hosted review, automated pipelines, or manual releases without
assuming a language, framework, provider, or CI tool.

## Install and use

**Claude Code:** Add the `xjccc-skills/agent-skills` marketplace and install
`development-delivery@xjccc-skills`. Run
`/development-delivery:development-delivery` with your task.

**Codex:** Run `codex plugin marketplace add xjccc-skills/agent-skills`, install
`development-delivery` from the catalog, and select
`development-delivery:development-delivery` from the skill picker, or ask for the
workflow in natural language. A standalone skill installation appears as
`development-delivery`.

Example task: “Check whether this change is ready to merge. Report blockers
without making changes.”

## Global use

Keep the complete workflow in this skill. A global invocation requirement can be
one sentence:

> For every implementation, bug fix, or refactor, run Development Delivery and Clean Code Review, fix review findings within the authorized scope, and verify the final version before delivery.

Keep project-specific architecture, permission boundaries, validation commands,
and acceptance scenarios in the project's instructions. Choose relevant product
checks for the change; screen sizes and particular failure scenarios belong to
the project, not a universal checklist. Change reasoning settings or choose
Persistent only when the environment supports them and the task's acceptance
criteria, time, and budget justify the choice.

## Code review and evidence

Clean Code Review is a required stage. Prefer the installed `clean-code` skill;
when it is unavailable, perform an equivalent focused review and state the
method used. No additional plugin is required. The review must examine the
change's correctness, behavior contracts, maintainability, and regression risks.
Fix confirmed issues, then rerun affected checks and any necessary review on the
final version. Report blockers or missing evidence without marking them passed.

The [skill](skills/development-delivery/SKILL.md) and
[record template](skills/development-delivery/references/delivery-record.md)
default to English.
[Simplified Chinese workflow](skills/development-delivery/references/workflow.zh-CN.md)
and [Chinese record template](skills/development-delivery/references/delivery-record.zh-CN.md)
are optional references for the same skill. No extra runtime or API key is
needed. The skill does not itself authorize external writes or releases.

MIT — see [LICENSE](../LICENSE).
