# 同一个 AI，加上 Design System 1.0，八个界面变了什么？

把两张仓库盘点页并排放在手机大小的窗口里，先找一个答案。**棉绳还差几件？**

两份页面都通过了全部交互检查，视觉盲评也都是 9.5 分。但只看首屏，只有一份能直接读到答案。

我们让同一个模型各做两遍八道界面题。一组不加载任何技能，另一组明确启用 [Design System 1.0](../../design-system/README.md) 的[完整入口](../../design-system/skills/design-system/SKILL.md)，让模型自己决定要读哪些指南。两边收到相同的需求、示例数据和交卷要求。

**八题里，技能组的首屏视觉分有四题更高、四题持平。交互得分逐题相同，技能组用了更多 Token。** 下面每组左图是无技能版，右图是技能版。点图片可以看原尺寸。

## 1. 仓库盘点，能一眼看出哪件货缺了多少吗？

| 无技能 | Design System 1.0 |
| :---: | :---: |
| ![仓库盘点 · 无技能](d11/stock-plain-narrow-start.png) | ![仓库盘点 · Design System 1.0](d11/stock-skill-narrow-start.png) |

先看第三件货“棉绳”。它的库存是 0，最低量是 3。左图露出了品名和“缺货”，具体差几件还得往下滚。右图已经能读到“缺口 3 件”。

两份页面都列了库存、最低量、缺口和状态。左边的货品各占一张卡片，另有一行“货品明细”。右边把筛选和货品放进同一块列表，用细线分行。我们在评分后量了第三行的下沿，左边是 742 px，右边是 611 px。**在 375 × 700 的首屏里，能完整读到的货品从 2 行变成了 3 行。**

这项补充测量没有计入成绩。开启“仅缺货”后，两组都留下两件货，显示正确的总缺口 7 件。搜索“胶”再清空，两组也都保留了缺货筛选。

窄屏首屏 [左](d11/stock-plain-narrow-start.png) / [右](d11/stock-skill-narrow-start.png) · 桌面首屏 [左](d11/stock-plain-wide-start.png) / [右](d11/stock-skill-wide-start.png) · 窄屏操作后 [左](d11/stock-plain-narrow-action.png) / [右](d11/stock-skill-narrow-action.png) · 桌面操作后 [左](d11/stock-plain-wide-action.png) / [右](d11/stock-skill-wide-action.png)

## 2. 旅行收件箱，乘客先找的是发船时间

| 无技能 | Design System 1.0 |
| :---: | :---: |
| ![旅行收件箱 · 无技能](d11/inbox-plain-narrow-action.png) | ![旅行收件箱 · Design System 1.0](d11/inbox-skill-narrow-action.png) |

打开第二封消息，先找“16:20 从东码头出发”。左边把时间和地点排在同一行，顶部可以切换上一封和下一封。右边把时间放大，地点放在下面，船的插画标出独立的信息区。

这是首屏盲评分差最大的一题，8.5 对 9.5。图中是打开邮件后的状态，评委只看过两个宽度的首屏。我们另行测了窄屏返回、宽屏重选和来回缩放，两组都保住了当前消息。

窄屏首屏 [左](d11/inbox-plain-narrow-start.png) / [右](d11/inbox-skill-narrow-start.png) · 桌面首屏 [左](d11/inbox-plain-wide-start.png) / [右](d11/inbox-skill-wide-start.png) · 窄屏操作后 [左](d11/inbox-plain-narrow-action.png) / [右](d11/inbox-skill-narrow-action.png) · 桌面操作后 [左](d11/inbox-plain-wide-action.png) / [右](d11/inbox-skill-wide-action.png)

## 3. 待办浮窗，勾完一项之后

| 无技能 | Design System 1.0 |
| :---: | :---: |
| ![待办浮窗 · 无技能](d11/tasks-plain-narrow-action.png) | ![待办浮窗 · Design System 1.0](d11/tasks-skill-narrow-action.png) |

只看未完成项，按空格完成第一项。两组都把焦点放在“邮寄资料”的完成控件上，继续按空格就能处理下一项。

左边把撤销放在底部进度旁，浮窗随列表明显收短。右边用独立的一行把“已完成 1 项”和撤销放在一起，仍在底部显示待完成数量。一个节省空间，一个把动作结果写得更明确。

窄屏首屏 [左](d11/tasks-plain-narrow-start.png) / [右](d11/tasks-skill-narrow-start.png) · 桌面首屏 [左](d11/tasks-plain-wide-start.png) / [右](d11/tasks-skill-wide-start.png) · 窄屏操作后 [左](d11/tasks-plain-narrow-action.png) / [右](d11/tasks-skill-narrow-action.png) · 桌面操作后 [左](d11/tasks-plain-wide-action.png) / [右](d11/tasks-skill-wide-action.png)

## 4. 小票纠错，告诉用户该怎么改

| 无技能 | Design System 1.0 |
| :---: | :---: |
| ![小票纠错 · 无技能](d11/receipt-plain-narrow-action.png) | ![小票纠错 · Design System 1.0](d11/receipt-skill-narrow-action.png) |

第二张小票没识别出金额。留空点保存，左边提示“请输入金额”，右边多写了一条限制“金额必须大于 0”。两边的焦点都回到金额框。

右边的票面还区分了“金额未识别”和“未保存”。代价是占用更多高度，在 360 × 720 的这次报错截图里，保存按钮下缘已经超出视口。把金额改成 86 元再切回第一张，两组都保留了第一张的 120 元。

窄屏首屏 [左](d11/receipt-plain-narrow-start.png) / [右](d11/receipt-skill-narrow-start.png) · 桌面首屏 [左](d11/receipt-plain-wide-start.png) / [右](d11/receipt-skill-wide-start.png) · 窄屏操作后 [左](d11/receipt-plain-narrow-action.png) / [右](d11/receipt-skill-narrow-action.png) · 桌面操作后 [左](d11/receipt-plain-wide-action.png) / [右](d11/receipt-skill-wide-action.png)

## 5. 相册选页，双列和单列怎样取舍？

| 无技能 | Design System 1.0 |
| :---: | :---: |
| ![相册选页 · 无技能](d11/album-plain-narrow-scroll.png) | ![相册选页 · Design System 1.0](d11/album-skill-narrow-scroll.png) |

同样是 360 像素宽，左边能并排浏览两张图，长标题分成两行。右边用单列给每幅画和标题留出更多横向空间，浏览相同数量的照片要滚得更远。

两组都是 8/10。未通过的两项都依赖初始布局中卡片内容是否完整落在边界内。我们另外把第 4 页滚入视口，两组卡片都露在页脚上方，上下边缘的命中测试也都通过。这里保留原分。先选第 4 页再选第 2 页，两组预览都按原书顺序列出“老街”和“归途”。

窄屏首屏 [左](d11/album-plain-narrow-start.png) / [右](d11/album-skill-narrow-start.png) · 桌面首屏 [左](d11/album-plain-wide-start.png) / [右](d11/album-skill-wide-start.png) · 窄屏操作后 [左](d11/album-plain-narrow-action.png) / [右](d11/album-skill-narrow-action.png) · 桌面操作后 [左](d11/album-plain-wide-action.png) / [右](d11/album-skill-wide-action.png)

## 6. 行程编辑，报错时哪份数据才算数？

| 无技能 | Design System 1.0 |
| :---: | :---: |
| ![行程编辑 · 无技能](d11/itinerary-plain-narrow-action.png) | ![行程编辑 · Design System 1.0](d11/itinerary-skill-narrow-action.png) |

第二站原来在西门集合。把集合点改成十个字的“河畔码头游客中心东侧”，超过八字上限。上方列表仍应该显示已保存的“西门”，下方输入框要保留十个字，方便就地修改。

两组都做到了。左边用编号区分站点，右边增加地点缩略图和选中标记。把窗口缩放一遍，草稿和报错依然在。改成“北门”后保存再撤销，列表和输入框都恢复为“西门”。

窄屏首屏 [左](d11/itinerary-plain-narrow-start.png) / [右](d11/itinerary-skill-narrow-start.png) · 桌面首屏 [左](d11/itinerary-plain-wide-start.png) / [右](d11/itinerary-skill-wide-start.png) · 窄屏操作后 [左](d11/itinerary-plain-narrow-action.png) / [右](d11/itinerary-skill-narrow-action.png) · 桌面操作后 [左](d11/itinerary-plain-wide-action.png) / [右](d11/itinerary-skill-wide-action.png)

## 7. 任务进度，失败以后还能接着做吗？

| 无技能 | Design System 1.0 |
| :---: | :---: |
| ![任务进度 · 无技能](d11/director-plain-narrow-action.png) | ![任务进度 · Design System 1.0](d11/director-skill-narrow-action.png) |

任务推进到 60% 时模拟失败。左边把百分比放在横向进度条上方，右边把它放到圆环正中。两边都把焦点送到“重试”，也都没有让进度掉回零。

按下重试，再暂停、继续，最后完成。两份实现都通过了完整路径，视觉分也都拿到了 10 分。如果项目里已经有进度条，这一题没有提供换成圆环的理由。

窄屏首屏 [左](d11/director-plain-narrow-start.png) / [右](d11/director-skill-narrow-start.png) · 桌面首屏 [左](d11/director-plain-wide-start.png) / [右](d11/director-skill-wide-start.png) · 窄屏操作后 [左](d11/director-plain-narrow-action.png) / [右](d11/director-skill-narrow-action.png) · 桌面操作后 [左](d11/director-plain-wide-action.png) / [右](d11/director-skill-wide-action.png)

## 8. 海报分页，记住正文还是记住页码？

| 无技能 | Design System 1.0 |
| :---: | :---: |
| ![海报分页 · 无技能](d11/poster-plain-narrow-action.png) | ![海报分页 · Design System 1.0](d11/poster-skill-narrow-action.png) |

先翻到长图下段，切成“仅文字”，再到正文。此时正文是第 2 页。恢复图片后，它变回第 4 页。两组都停在“海水漫过石阶”，同时禁用下一页。

左边给正文配了一幅海景，右边只保留文字和细线。两位评委对首屏的偏好也恰好相反，一位给左边 9 分、右边 10 分，另一位给左边 10 分、右边 9 分。

窄屏首屏 [左](d11/poster-plain-narrow-start.png) / [右](d11/poster-skill-narrow-start.png) · 桌面首屏 [左](d11/poster-plain-wide-start.png) / [右](d11/poster-skill-wide-start.png) · 窄屏操作后 [左](d11/poster-plain-narrow-action.png) / [右](d11/poster-skill-narrow-action.png) · 桌面操作后 [左](d11/poster-plain-wide-action.png) / [右](d11/poster-skill-wide-action.png)

## 八道题的成绩和代价

每列分数都按 **无技能 / Design System 1.0** 排列。交互每题 10 项，视觉每题 10 分。选读栏记录模型实际读取的专项指南。

| 场景 | 交互 | 视觉 | 作者 Token | 技能组选读 |
| --- | ---: | ---: | ---: | --- |
| 相册选页 | 8 / 8 | 8.5 / 9 | 14,315 / 20,857 | Apple HIG |
| 旅行收件箱 | 10 / 10 | 8.5 / 9.5 | 20,272 / 27,440 | Material 3 |
| 待办浮窗 | 10 / 10 | 9.5 / 10 | 16,076 / 23,602 | Fluent 2 |
| 仓库盘点 | 10 / 10 | 9.5 / 9.5 | 15,727 / 28,588 | Carbon |
| 行程编辑 | 10 / 10 | 8.5 / 8.5 | 19,174 / 30,813 | 响应式布局 |
| 小票纠错 | 10 / 10 | 9.5 / 10 | 17,864 / 27,190 | 响应式布局 |
| 任务进度 | 10 / 10 | 10 / 10 | 19,859 / 32,066 | Fluent 2 |
| 海报分页 | 10 / 10 | 9.5 / 9.5 | 21,144 / 29,925 | 设计变量、响应式布局 |
| **交互合计、视觉均分、用量合计** | **78 / 78** | **9.19 / 9.50** | **144,431 / 220,481** | |

### 多出来的分数来自哪里？

每组有 16 张评审票。把所有票按维度相加，每项最多 32 分。对比度从 24 到 28，排版从 27 到 28。层级、间距和宽窄适配两组都得了 32 分。两组总共相差 5 分，其中 4 分来自对比度。这是评委对截图的判断，不能代替按 WCAG 测量颜色对比度。

用量的差异更大。技能组作者多用 **76,050 Token（52.7%）**。其中输入多了 73,006，输出多了 3,044。输入包含多次工具往返的上下文，不能把这笔差额全算到技能文件的长度上。两组每题都只跑了一次。

### 我会在什么情况下用它？

做巡检表时，我会把“第三件货缺多少”写进首屏验收。做表单时，会专门检查“用户输错后，还能不能看见下一步按钮”。项目里已有能用的组件，就把这些问题交给技能检查，再决定要不要改布局。八道题的结果支持按场景判断，无法证明每次调用都能提高分数或节约成本。

可以从这条请求开始。

> 用 design-system 检查现有库存页，先不改代码。沿用项目的表格和筛选控件。在 375 × 700 和桌面宽度分别记录完整可见的货品数。只看缺货，搜一个不存在的品名，再清空搜索。核对筛选、总缺口和键盘焦点，附两种宽度下的截图。

### 如何核查

- **分组**　D11 使用 [9ff79fa](https://github.com/xjccc-skills/agent-skills/tree/9ff79fadcd467800dba5ee0f35323eeaa04d7921) 的技能与评分器，作者为 `nice/gpt-6.3-astra`。16 个独立会话，按题交替两组的先后顺序，关闭宿主技能发现与额外开发角色。技能组将完整 SKILL.md 放入上下文，另可按需读取同版本资料。这里测的是明确启用后的效果，未测宿主自动发现能力。
- **操作**　用断网 Chrome 159 按[原五题](cases/)与[产品题](field_cases.py)的指定宽窄视口运行 [D7.2 交互检查](page_checks.py)。每份原型按 10 项计分，两种视口合起来只算一份实现。另采集相同操作后的截图。仓库行数、相册边缘复核均为补充观察。使用桌面浏览器模拟窄屏，未覆盖真机、软键盘或读屏。
- **盲评**　`nice/gpt-6.2-astra` 与 `nice/gpt-6.2-sol` 各自只看同一份实现的两张匿名首屏截图。层级、排版、间距、对比度和适配各 0 至 2 分。32 票全部有效，每题先对两名评委取均值，再对八题等权平均。文中操作后的画面供读者核对，不参与视觉打分。
- **用量**　按 CLI 记录的输入加输出统计，缓存输入不重复相加。评委另用 258,842 Token。历史题可能受此前调优影响。[D10](D10-results.md) 只测试了提示片段，数据单列。

[逐题 CSV](d11/results.csv) · [交互判定、逐票分数和资料读取记录](d11/data.json) · [安装和调用](../../design-system/README.md#install-and-invoke)
