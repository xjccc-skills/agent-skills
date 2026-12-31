# Design System 1.0

Plan the visual decisions for a screen before implementation. Use the
[design-system entry](skills/design-system/SKILL.md) on its own or with
Development Team. The host chooses the model. No framework, package install
in the target project or network connection is required to read the guides.

## 同一个需求，加载设计技能后有什么变化？

Design System 先查项目里的组件、主题和设计记录，再按问题选读指南。比如数据表看金额与单位，紧凑工具看键盘焦点，表单看出错后能否继续编辑。

我们用同一模型完成八道界面题，分别测试无技能和完整的 Design System 1.0。每题每组各生成一次，两个评委只看匿名的宽窄首屏。技能组视觉分四题更高、四题持平，交互逐题同分，作者用量多了 52.7%。

| D11 八题对照 | 无技能 | Design System 1.0 |
| --- | ---: | ---: |
| 视觉均分 | 9.19/10 | 9.50/10 |
| 通过的交互检查 | 78/80 | 78/80 |
| 作者 Token | 144,431 | 220,481 |

**仓库盘点**　375 × 700 首屏完整显示的货品从两行变成三行。右图不滚动就能查到棉绳缺 3 件。两组的库存、最低量和缺口字段都在，行数是评分后的补充观察。

| 无技能 | Design System 1.0 |
| :---: | :---: |
| ![仓库盘点 · 无技能](../evals/design-system/d11/stock-plain-narrow-start.png) | ![仓库盘点 · Design System 1.0](../evals/design-system/d11/stock-skill-narrow-start.png) |

**待办浮窗**　完成第一项后，两边的键盘焦点都移到下一项。左边把撤销放进底栏，右边把反馈和撤销放在一起。这组图记录的是操作后的状态。

| 无技能 | Design System 1.0 |
| :---: | :---: |
| ![待办浮窗 · 无技能](../evals/design-system/d11/tasks-plain-narrow-action.png) | ![待办浮窗 · Design System 1.0](../evals/design-system/d11/tasks-skill-narrow-action.png) |

[八组图文对照](../evals/design-system/D11-results.md) · [逐题数据](../evals/design-system/d11/results.csv) · [离线看图](../evals/design-system/d11/index.html)（保留同目录图片，在本地打开） · [早期三段提示实验](../evals/design-system/D10-results.md)

## 使用方法

- **已有项目**　先读项目记录、主题、公共控件和相邻页面。已确定的模式直接复用。小修只检查受影响状态。
- **新页面或改版**　先确定主要任务和视觉层级。按问题选读 Apple HIG、Material 3、Fluent 2 或 Carbon。需要时再读排版、色彩、响应式布局、无障碍或设计变量。每个界面保留一套主要视觉语言。
- **需要设计稿**　有确认稿时沿用它。用户需要探索方向时，可用宿主提供的图像能力生成概念稿。无图像能力时明确说明，按需给出可渲染原型。用相同内容、视口、字体和主题对照实现。图片无法验证点击与恢复行为。
- **需要长期记录**　按[模板](skills/design-system/assets/DESIGN.md)生成或局部更新项目的设计文档。已有等价文档时沿用原位置。用真实主题键和组件路径标清来源，区分已确认规则和提议。
- **需要实现**　把决策交给对应开发者，审查者只读核验。遇到已确认问题，由负责修改的人修复后重新渲染并验证受影响的交互。没有运行过的平台单独标出。

### 可以直接使用的请求

> 用 design-system 检查现有相册编辑器，沿用公共工具栏和已确认的设计稿。输出窄屏下标题、保存和错误提示的布局建议，先不改文件。

> 为待办浮窗更新项目 DESIGN.md，保留已有配色和平台例外。写明长标题、窗口缩放、键盘焦点与撤销的验收步骤。

> 用 Development Team 改造库存对照页。按需调用 design-system，复用现有表格和筛选组件。在手机和桌面分别检查缺货、空状态和筛选恢复。

### 选读与交接

先读入口的 `First pass`，保留题面指定的首屏、数据和操作顺序。现有模式已能满足需求时就停下。遇到未解决的问题，选最相关的一份参考页，只读它的 `First pass`。需要更多依据时才展开后续的 `Screen decisions` 或 `Details`。独立问题可以另外选读，已确认的项目规则无需重复加载。

例如，窄屏表格数值难对齐时先看 Carbon，编辑草稿在切换布局时丢失则看响应式布局。无需根据模型名称分配指南，也不要求安装开发角色插件。

按任务选择参考页，沿用项目现有视觉语言。图片浏览先看内容与固定操作栏，列表详情看分栏和返回，紧凑工具看命令和焦点，数据对照看数值排版与筛选，表单编辑看跨屏草稿与校验。通用入口能解决时即可停止，存在未决问题时只读最相关的一段提示。改变数据或恢复流程时，核对一次操作前后和失败后的状态。调整首屏时，分别核对窄屏与宽屏的主操作、文字、间距和遮挡。已有的核对结果可以复用。

[D6 实测](../evals/design-system/D6-results.md)中两份商品页就能改变交互排名。[D7 盲测](../evals/design-system/D7.md)把短入口、按需选读和两项自检分开，按回归题、产品题和保留题检查效果与消耗。

例如调整 Windows 待办浮窗的键盘操作，先确认按键和点击共用一次状态更新。筛选导致当前行消失时，将焦点移到可继续操作的位置。撤销后检查内容、顺序和筛选是否保留。命令溢出或辅助技术仍有疑问时再读 Fluent 2 后续内容或无障碍规范。仅修复保存接口时，无需加载设计材料。

已有项目设计稿和视觉规范优先。若宿主只支持手动选择，直接点名 `design-system`。需要在项目中固定调用条件时，可以把以下约定加入项目已有开发说明。

> 新增页面、改版或修改共享视觉规则时，先复用已确认的设计决策。仍有未决设计问题时调用 design-system，把组件、主题键、关键状态和验收示例交给开发与审查人员。

## Install and invoke

Use a checkout or marketplace revision that contains this plugin. A draft
branch does not change a default-branch installation.

| Host | With the xjccc-skills marketplace already registered | Entry |
| --- | --- | --- |
| Codex | `codex plugin add design-system@xjccc-skills` | `design-system:design-system` |
| Claude Code | `/plugin install design-system@xjccc-skills` | `/design-system:design-system` |

For a standalone copy, keep the entire `skills/design-system/` directory
together, including `references/`, `assets/` and `agents/`. Use the host's
skill selector or request `design-system` by name. The optional team
integration uses the host's skill discovery. It adds no background process.

## Example handoff

A user selects a third photo on a wide screen and starts editing its
caption. In the compact layout the editor keeps the same photo and draft.
The builder reuses the project's text field and save action. The reviewer
checks both sides of the pane transition, including an invalid caption,
retry and back navigation. A browser result covers the web target only.
