# development-delivery

Define observable acceptance, choose the local change, readiness, release, or
incident route, and verify the result. Every implementation, fix, and refactor
requires **Development Delivery** and **Clean Code Review**, followed by fixes
and verification of the final candidate. Authorization stays with the task.

## Install and use

**Claude Code:** Add the `xjccc-skills/agent-skills` marketplace and install
`development-delivery@xjccc-skills`. Invoke `/development-delivery:deliver`.
The original `/development-delivery:development-delivery` remains available.

**Codex:** Run `codex plugin marketplace add xjccc-skills/agent-skills`, install
`development-delivery`, and select `development-delivery:deliver`.
The original `development-delivery:development-delivery` remains available.

The plugin includes both skill directories. For standalone use, install
`skills/deliver` and `skills/development-delivery` as sibling skill directories.
Use `$deliver` or `$development-delivery` in Codex; use `/deliver` or
`/development-delivery` in Claude Code. The `deliver` shortcut delegates to the
canonical workflow and is incomplete if copied alone. The `clean-code` name is unchanged.

Example: “Check whether this change is ready to merge. Report blockers without
making changes.” No additional runtime or API key is required.

## Global use

Keep the full workflow in the skill and use one global invocation requirement:

> For every implementation, fix, or refactor, run Development Delivery and Clean Code Review, fix confirmed findings within authorization, and verify the final candidate before delivery.

Keep project-specific architecture, permissions, compatibility, checks, and
acceptance requirements in the project's instructions. Read the
[conditional guidance](skills/development-delivery/references/conditional-guidance.md)
for instruction maintenance or available reasoning/Persistent controls.

## Workflow and optional records

Use the [English workflow](skills/development-delivery/SKILL.md) or
[Chinese workflow](skills/development-delivery/references/workflow.zh-CN.md).
Use the [English record](skills/development-delivery/references/delivery-record.md)
or [Chinese record](skills/development-delivery/references/delivery-record.zh-CN.md)
only when a handoff or incident record helps. The workflow does not authorize
external writes or releases by itself.

MIT — see [LICENSE](../LICENSE).
