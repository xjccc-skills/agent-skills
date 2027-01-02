# Development Team

Use one role for a focused task or ask the coordinator to divide a change among
the relevant roles. Each folder under `skills/` works on its own. The team
can work in one session or delegate when the host supports it.

Use [integration checks](skills/development-team/references/integration.md)
for unexplained mismatches or recovery after external effects.
Load the role guide when selecting unfamiliar roles.
A focused task can proceed without extra roles or a particular model.

## Choose an entry

| Skill | Example request |
| --- | --- |
| [development-team](skills/development-team/SKILL.md) | Find the clients and services involved in a retry and verify the same failure case across them. |
| [feature-architect](skills/feature-architect/SKILL.md) | Plan the contract and divide ownership of generated clients. Leave the code unchanged. |
| [frontend-builder](skills/frontend-builder/SKILL.md) | Preserve the draft on return in the browser and the mini app. |
| [client-builder](skills/client-builder/SKILL.md) | Restore upload status when the mobile app resumes or a desktop window reopens. |
| [backend-builder](skills/backend-builder/SKILL.md) | Return the original receipt on a retry after the first response was lost. |
| [ui-reviewer](skills/ui-reviewer/SKILL.md) | Compare the edit flow with the keyboard open on mobile web and native iOS. |
| [code-reviewer](skills/code-reviewer/SKILL.md) | Review the diff for duplicate writes and missing regression cases without editing it. |
| [qa-verifier](skills/qa-verifier/SKILL.md) | Check whether the current build meets each release criterion. Report gaps and leave it unpublished. |

## How the team chooses roles

The coordinator reads project instructions, relevant manifests, entry points
and build targets. It assigns work by the behavior that needs to change.
A dependency elsewhere in the repository does not add a platform to the task.

- Web pages and mini apps use `frontend-builder`. For a page in a webview,
  involve `client-builder` if the app host or bridge is also affected.
- Native and cross-platform apps use `client-builder`. Follow each target's
  toolchain, whether it uses Swift, Kotlin, Flutter, React Native or a desktop framework.
- A worker retry fix can use `backend-builder` alone. For other targets such as
  a CLI, use an available specialist skill or handle the task directly.

Give shared code one owner and check the affected targets separately. For fault
isolation, divide independent evidence boundaries and share the same safe case
identifiers and time range; avoid duplicate requests. Load only relevant role
guidance rather than the entire roster. These are instructions for the host
agent. No background scanner is installed.

## Install and invoke

**Codex** — Add the marketplace once and install the plugin.

```sh
codex plugin marketplace add xjccc-skills/agent-skills
codex plugin add development-team@xjccc-skills
```

Select `development-team:development-team` to coordinate or
`development-team:ui-reviewer` for a focused review.

**Claude Code** — Add the marketplace once and install the plugin.

```text
/plugin marketplace add xjccc-skills/agent-skills
/plugin install development-team@xjccc-skills
```

Invoke `/development-team:development-team` or `/development-team:ui-reviewer`.
Substitute any entry from the table after the colon.

**Single skill** — Copy just the desired directory, such as
[`skills/ui-reviewer/`](skills/ui-reviewer/), into a skill search location for
your host. Keep the folder name and its contents. Invoke `$ui-reviewer` in
Codex or `/ui-reviewer` in Claude Code. The same works for the coordinator.

## Handoffs and verification

Give the team a goal, allowed changes and an observable example. Share a
checkpoint in the conversation or an existing project record when pausing.
Include the revision, local work, verified outcomes, open risks and next step.
The coordinator checks those facts on resume. It creates no required tracking
files, background service or fixed set of workers. Role selection depends on
work and available capabilities. The host decides which model runs each role.

For example, if a sender and reader each pass independently but the new payload
fails in transit, inspect their connection before requesting either rewrite.
See the [worked example](skills/development-team/references/roles.md) for
a case where a passing round trip hides errors in both components.

Project instructions still govern acceptance, commands and permissions.
Keep existing Development Delivery and Clean Code Review requirements.
The coordinator can perform the checks directly when those plugins are
unavailable. A single-worker pass is self-review. A readiness decision
does not grant release permission.

## 中文示例

- 团队协作可选 `development-team:development-team`，例如「修复断网重试后订单重复的问题。先从项目入口确认涉及哪些端和服务，再分工验证重试后只有一笔订单。」
- 网页和小程序可选 `development-team:frontend-builder`。手机和桌面应用可选 `development-team:client-builder`。两者都按项目实际使用的技术栈执行检查。
- 只做界面审查可选 `development-team:ui-reviewer`，例如「检查手机网页和 iOS 原生应用的保存按钮，分别列出键盘弹起后的证据。缺少实测的端标为待验证。」
- 只安装单个角色时，保留该角色的完整目录即可。各角色都能独立使用，无需改动业务仓库的开发规则。

MIT — see [LICENSE](../LICENSE).
