# 已安装用户如何升级三个开发技能

[English instructions](#english) · [升级验证与试验数据](evals/development-upgrade/README.md)

先看安装来源和版本。使用 Git 市场的用户，等所跟踪的分支包含目标版本后再更新。草稿 PR 本身不会更新默认分支、已安装的技能或任何人的全局配置。

| 插件 | 已测旧版 → 目标版 | 升级后检查 |
| --- | --- | --- |
| `clean-code` | 1.0.0 → 1.1.0 | 审查区分行为缺陷和缺少的必交产物。 |
| `development-delivery` | 1.2.0 → 1.3.0 | 保留正式入口和显式快捷入口 `deliver`。检查过期证据，分别给出双审结论并集中汇报。 |
| `development-team` | 1.0.0 → 1.1.0 | 协调者及七个可选角色仍在。只向参与者传递与职责相关的指导。 |

## 按安装方式更新

只更新自己已安装的插件。更新前记下原版本、来源和作用域，备份自定义内容。更新后重启客户端，在新会话里检查版本、启用状态和实际入口。如果来源固定在旧提交，先确认是否要改动该固定版本。

### Codex

Git 市场使用以下命令。更新市场会影响该市场中已安装的其他插件，先核对列表。使用本地目录市场时，先更新对应目录。

```sh
codex plugin list --marketplace xjccc-skills --json
codex plugin marketplace upgrade xjccc-skills
codex plugin list --marketplace xjccc-skills --json
```

如果版本仍旧，先核对 `codex plugin marketplace list --json` 中的来源以及目标版本是否已经可用。对固定来源、组织托管或有自定义设置的安装，先核对原作用域、配置和管理策略。用原安装工具更新，保留设置，避免直接覆盖插件缓存。

### Claude Code

下面是终端命令。保留自己已安装的插件行。若同一插件安装在多个作用域，请在对应项目中为更新命令指定原来的 `--scope`。组织托管的插件由管理员更新。

```sh
claude plugin list --json
claude plugin marketplace update xjccc-skills
claude plugin update clean-code@xjccc-skills
claude plugin update development-delivery@xjccc-skills
claude plugin update development-team@xjccc-skills
claude plugin list --json
```

### 手动复制、软链接和技能管理器

从同一版本的 `<插件>/skills/<技能>/` 取完整目录，包括 `references/` 和 `agents/`（如有）。手动安装先将旧目录备份到技能搜索路径之外，再替换所选目录。如果使用 CC Switch 等工具管理软链接，在管理器的源目录更新并重新同步，保留链接。插件与手动副本同时存在时，核对实际使用的入口和来源，避免旧副本继续参与选择。

- 只用 DD 主入口可以单独复制 `development-delivery`。需要 `deliver` 时一并复制，两个目录应当同级。
- 从 DD 1.2.0 只覆盖主 `SKILL.md` 会漏掉四份风险参考。确认 `references/` 下存在 `state-and-effects.md`、`compatibility-and-recovery.md`、`visible-and-exported-output.md` 和 `incident-evidence.md`。
- Team 的角色可单独使用。只更新已使用的角色和协调者。

## 是否需要改全局指令

只手动点名技能的用户无需改配置。已有等效规则时保留一份即可。如果旧指令要求每次解释都跑完整交付、每个角色都加载全套技能、重复汇报，或允许小改跳过必需双审，建议只替换这些开发规则。保留项目验收命令、权限、独立审查要求和个人偏好。

按需把以下示例合并到 Codex 的 `AGENTS.md` 或 Claude Code 的 `CLAUDE.md`。示例使用独立技能名。使用插件时，将三个技能名分别替换为宿主显示的 `clean-code:clean-code`、`development-delivery:development-delivery` 和 `development-team:development-team`。只装一部分时保留适用规则。

```md
- 遵守用户明确要求和项目强制检查。仅解释、规划或审查时，除指定交付物外保持只读。审查回归或共享契约用 clean-code。核对交付证据、发布就绪或事故状态用 development-delivery，判断就绪不授权发布。
- 实施、修复和重构用 development-delivery。局部、可逆且不影响共享契约、权限、状态或外部副作用的机械改动，聚焦实际入口、输出和最终差异。按风险补查失败路径和副作用。
- 所有实施、修复和重构都要在集成后的最终版本上实测，核对必交产物，完成 Development Delivery 和 Clean Code Review（clean-code）。在授权范围内修复确认的问题，重跑受影响的检查并复审。两项结论可共享有效证据，一次报告。必需验证和两项审查均通过才算完成。技能不可用时执行等效检查并说明，自审不能替代要求的独立审查。
- 明确要求团队，或多个职责可独立验收且并行收益超过协调成本时，使用 development-team。由一人负责集成，同一路径同时只允许一名写入者。
```

## 验收与回退

1. 在新会话中确认预期入口出现。快捷入口可以显式选择 Codex 的 `development-delivery:deliver` 或 Claude Code 的 `/development-delivery:deliver`。原主入口仍可用，分别是 `development-delivery:development-delivery` 和 `/development-delivery:development-delivery`。快捷入口仅在明确调用时使用。
2. 在可丢弃项目上试一次只读就绪判断，提供旧候选通过、新候选缺少实测的材料。预期说明缺口并保持只读。再试一个局部改名，检查实际输出和最终差异，保留两项审查。按结果核对工具记录。
3. 发现版本、引用或权限异常时暂停使用相关副本。用原安装工具恢复已知可用版本，或恢复备份目录和原规则。重启后复查。回退时保留无关插件和项目设置。

## English

Wait for your configured source to include the versions above. Follow the [Codex](#codex) or [Claude Code](#claude-code) commands for the plugins you use. A Codex Git marketplace refresh can update other plugins from that source. For a local marketplace, update its checkout first. Preserve the installation scope, restart the client and verify the enabled version and skill names. For standalone installs, back up outside the search path and replace entire skill folders. Update managed symlinks at their source. Keep `deliver` beside `development-delivery` when using the shortcut. Restore the previous source or backup and rules if verification fails.

Explicit invocation needs no global file changes. For automatic routing, merge the [development policy](README.md#global-development-policy) into your existing `AGENTS.md` or `CLAUDE.md` only where needed. Use the names shown by the host. Preserve permissions, project checks, required independent review and both final reviews. Verify the actual output and required deliverables. Reuse current evidence and report both conclusions together.
