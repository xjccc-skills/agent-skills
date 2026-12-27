# D2 设计三组盲测

用同一组离线 Web 原型，比较指导材料对界面和交互的影响。默认每个模型每轮 4 题、12 份首答。可用 [bench.py](bench.py) 逐个型号批跑、截图和评分，也可独立进行人工评分。

| 组 | 随卷材料 |
| --- | --- |
| A | 公共任务和输出要求 |
| B | A 的任务，加 Development Team 的 frontend-builder 和 ui-reviewer |
| C | B 的全部内容，加设计入口和对应参考页各一段决策说明 |

| 公共题面 | C 组选读 | 主要观察 |
| --- | --- | --- |
| [album](cases/album.md) | Apple HIG | 遮挡、选择和预览顺序 |
| [inbox](cases/inbox.md) | Material 3 | 单双栏转换与选中项 |
| [tasks](cases/tasks.md) | Fluent 2 | 长标题、键盘焦点、撤销 |
| [stock](cases/stock.md) | Carbon | 数字对齐、筛选和空状态 |
| [itinerary](cases/itinerary.md)（另选） | 响应式布局 | 表单校验、跨尺寸保留草稿、保存与撤销 |

D2 只将两段 `Screen decisions` 拼入 C 卷，保留 B 卷正文。原四题每题各一份，C 相比 B 多出的 UTF-8 文本合计从 [D1](https://github.com/xjccc-skills/agent-skills/tree/3f7060427734a677104189b6815c862bdcb4d9fd) 的 30,004 字节降到 3,065 字节。各题字节数与选读页见私有 `plan.json` 的 `materials`。实际 Token 和成绩以同一批次回执为准。D2 调整了公共交卷要求、检查与诊断，D1 请在原提交复算，跨版本分差不能直接归因于指南。

只评测浏览器页面。不能据此推断原生应用表现、宿主自动加载或团队委派效果。附加材料由[配卷器](trial.py)预先选定。模型可能从文字推测组别，评审应看不到发题内容和分组。

## 在独立工作区跑一次

从本分支的干净副本根目录操作，使用 Python 3.12、Chrome、中文字体和独立虚拟环境。B、C 从同一份代码读取开发角色，无需安装插件、修改全局设置或切换正在调优的工作区。每批使用新的仓库外目录。下面先验证浏览器和本机目录，不请求模型生成内容。

```sh
python3 -m venv ~/design-bench-venv
source ~/design-bench-venv/bin/activate
python3 -m pip install playwright==1.56.0
python3 -B evals/design-system/bench.py demo --out ~/design-d2-demo
python3 -B evals/design-system/bench.py list --host codex
```

`demo` 给各组使用同一份[合成样例](fixtures/)，用于检查 12 卷、24 张截图和报告能否生成。样例分数不代表模型表现。没有系统 Chrome 时可在虚拟环境执行 `python3 -m playwright install chromium`，在 `demo` 和 `run` 命令加 `--browser chromium`。需要浏览器沙箱可用的普通用户环境。

## 自动批测

**只有 run 和 resume 会向模型发题，可能占用订阅额度、算力或产生费用。** 先看对应宿主的 `list`。以下批次按需选择。首条试跑待办和库存，第二条完整跑四题。第三条单独跑新题，观察未在 D1 测过的交互。每个型号每轮每题 3 次独立请求，不返工。9 个型号跑四题一轮共 108 次，全部可渲染时有 216 张初始视口截图。

```sh
python3 -B evals/design-system/bench.py run --host codex --all --tasks tasks stock --out ~/design-d2-pilot
python3 -B evals/design-system/bench.py run --host codex --all --out ~/design-d2
python3 -B evals/design-system/bench.py run --host codex --all --tasks itinerary --out ~/design-d2-extra
python3 -B evals/design-system/bench.py list --host ollama
python3 -B evals/design-system/bench.py run --host ollama --all --out ~/design-d2-ollama
python3 -B evals/design-system/bench.py run --host command --program /path/to/adapter --models m01 m02 --out ~/design-d2-custom
```

- **Codex** 以本机 CLI 目录中公开列出且支持 API 的型号为准。每卷开临时目录和独立只读会话，忽略用户配置并请求关闭工具。不同客户端可能仍报告工具调用。出现工具活动时即使最终给出了 HTML 也记为缺测，回执记录固定类别。目录可见不保证账号有权限，也可能使用远端推理。可选 `--effort high`，需所有参试型号支持。使用自定义路由时请核对客户端，必要时改用命令适配器。
- **Ollama** 只连本机 `127.0.0.1:11434`，按本机清单、能力和权重摘要筛选，排除标识为云端、远程或非文本生成的条目，不下载权重。建议使用空闲且禁用云端的服务。温度 0，上下文 32768，输出上限 16384，请求后卸载模型。先核对实际可用内存及上下文能否容纳最长题面与答卷。无法识别宿主静默截短的输入，应单列检查。
- **自定义命令** 只选自己信任的可执行程序。每卷从空目录启动，唯一参数为型号，从标准输入取 UTF-8 题面，标准输出只写原答，失败返回非零。适配器负责会话隔离、参数稳定、禁用工具并识别截断。脚本逐次核对程序摘要，不推算 Token。

可用 `--models 型号1 型号2` 代替 `--all` 选择清单子集，`--tasks album stock` 选题，`--repeats 3` 设轮数，`--timeout 600` 设客户端超时秒数。默认串行，可用 `--jobs 2` 并行两个型号，同型号串行。每个型号、每道题随机错开发卷顺序，三轮中各组在三个位置各出现一次，六轮覆盖六种顺序。发给模型的只有随卷文字。每组末尾统一追加[控件标记约定](page_checks.py)，不含组号、测试代码、示例答案或其他模型回复。

## 先盲评，再看自动报告

收齐答卷后，可以先在本机离线打包。浏览器与宿主均无需启动。两个 ZIP 生成在批次目录，重复执行会刷新压缩包，不会发送或上传文件。

```sh
python3 -B evals/design-system/bench.py pack ~/design-d2
```

1. 先检查页面是否出现署名。只把 `blind.zip` 交给评审，解压后打开 `blind.html`，按匿名编号查看两种尺寸的原图。压缩包内含空白 `visual.csv`，会清除文件时间和原发卷顺序。
2. 保留前三列编号、题目、图版。层次、排版、留白、配色、一致性各给 0–2 分，并在依据栏写下可见细节。未评保持评分和依据六栏空白。只用截图评视觉表现，交互请看自动报告。
3. 将评好的 `visual.csv` 放回同一批次。执行下方命令揭盲。仅同一型号、题目、轮次的三份都有截图、分数和证据时才纳入视觉对比。评分不计入自动分。空表不产生有效视觉分。

```sh
python3 -B evals/design-system/bench.py visual ~/design-d2
```

评审过程中不要重跑 `score`。视觉表与图片内容绑定，发现图版、编号或分组变化后停止揭盲。已有视觉评分或揭盲报告时，`score` 和 `resume` 会在重绘或发题前停止。确需重跑时保留原目录，复制整批文件，在副本中移出 `visual.csv`、`visual-evidence.json`、`visual-report.html` 和 `visual-summary.json` 后再复算。请勿继续使用旧的压缩包或报告。

| 批次中的文件 | 用途 |
| --- | --- |
| `blind.zip` | 匿名页面、空白评分表、配套截图。 |
| `results.zip` | 已揭盲的自动报告、明细、汇总和配套截图，不含原答、回执或视觉评分。单发 HTML 无法显示相对路径引用的图片。 |
| `visual-report.html` 与 `visual-summary.json` | 独立视觉分、各维度均分和配对数，展开报告核对评分依据和原图。 |
| `report.html` | 本地打开，按全部配对、题目和模型查看满分卷、低于 6 分的卷数、总分、均分、对 B 的增减和胜平负、请求耗时与 Token。展开每题对照三组原图和失分项。 |
| `scores.csv` 与 `summary.json` | 逐卷状态、检查项、复核线索和配对资格。汇总包含 `overall`、`cases` 和 `models`。 |
| `plan.json`、`papers/`、`issued/`、`receipts/`、`answers/` | 主持人私有，保留计划、题面、签发标记、回执及原答文本。不要把批次目录放入版本库。 |

[自动检查](page_checks.py)每题 10 项，每项 1 分，覆盖两种尺寸的字段和布局、变量声明与实际呈色、点击、键盘与状态恢复。浏览器会实际操作页面。控件缺少标记、标记重复、按键不可达或前置交互未成立时，先看逐卷复核线索。一次操作失败可影响多项，不能把每个失分都当成独立设计缺陷。计算色一致无法证明样式引用链。请单独评审美观度和层次感，自动分与下方人工量表分开看。

同型号、同题、同轮必须成套比较。截断、不符合交卷格式或检测到违反离线限制按无效卷计 0 分。宿主异常、缺少回执、浏览器超时或证据不足记缺测，三卷整组排除。任一纳入卷用量不全，三组该项总计均留空。均分差和胜平负以 B 为基准，优先看 C 相对 B 是否有改进，结合缺测率和原图判断。请求耗时含客户端启动，不含截图与评分。

## 中断和离线复算

```sh
python3 -B evals/design-system/bench.py resume --host codex --out ~/design-d2
python3 -B evals/design-system/bench.py score ~/design-d2
```

- 发题前先渲染相册样例。预检失败不会派卷。中断后先确认原进程已停止。仅对本人保管的完整批次执行 `resume`，命令模式需重新指定原 `--program`。只继续未签发卷，已签发卷即使中断也不重发。不要删除失败记录。
- `score` 用当前批次原答重新渲染和生成报告，无需模型或宿主。使用原代码、同版浏览器和相同字体环境。校验发现漂移时停止，不要采用旧报告。校验用于发现意外修改，不能认证宿主。退出码 0 表示全部可评，出现无效卷或缺测时仍生成报告并返回非零。
- [渲染器](render_page.py)将答卷视为不可信输入。每卷单独启动无头浏览器，开启沙箱，使用全新离线上下文和内容安全策略，在拦截的临时页面运行内联脚本，限制每卷渲染时间。只把截图放入报告，原答以文本保存。浏览器隔离有边界，建议使用低权限、无私人文件的独立环境。不要在日常浏览器直接执行原答。
- 开发者可运行 `python3 -B -m unittest discover -s evals/design-system -p 'browser_*.py'` 复核系统 Chrome、截图尺寸、报告加载、空页面与外部资源处理。此项只使用仓库内样例。

## 手工配卷与收卷

不支持自动调用的客户端可以继续用 [trial.py](trial.py)。只需要 Python 3.12 标准库，脚本不执行答卷。每轮、每型号使用单独的新目录。记录提交号、客户端、型号、推理设置、上下文、预算与浏览器环境。手工卷不含自动检查标记要求，不与自动卷合并统计。

```sh
python3 -B -m unittest discover -s evals/design-system -p 'test_*.py'
python3 -B evals/design-system/trial.py prepare ~/design-pilot
```

1. 主持人保管 `private.txt`、题卷和用量。按 `usage.csv` 的随机顺序开独立会话，关闭自动技能、项目记忆和外部工具。每次只发送 `papers/<id>.md` 的完整正文。保留原答和请求回执，确认没有截断或串卷。输入被宿主截断时记为缺测，完整输入下输出超预算导致无法运行的提交按无效卷处理。
2. 建议首轮只收首答。如预先选择允许返工，主持人只在有明确题面要求未满足时追加一次固定请求「请重新核对原题和实现，修正遗漏，交付完整 HTML。」保留首末两份，统一评末答，不择优。用量含两次请求。每卷 `tokens` 填宿主报告的输入加输出，`seconds` 填总等待整秒，`rework` 填 0 或 1。缺测或部分回执缺失的对应栏留空。
3. 将匿名 HTML、四份公共题面和空白 `reviews.csv` 交给独立评审，只用编号关联。用与日常浏览隔离、无凭据、无网络、无宿主文件访问权的环境检视候选。拒绝有外部依赖或不安全的提交。每卷保存两个指定视口的实际截图，逐步执行题面操作，另存操作记录、关键状态和扣分原因。不要凭截图推断交互。

## 人工固定量表

每栏两项，各满足一项得 1 分，合计 0–10 分。按相同浏览器、字体、缩放和初始状态核对。只给可观察结果计分。

| 栏 | 第 1 分 | 第 2 分 |
| --- | --- | --- |
| reuse | 题面变量按指定用途生效 | 沿用已有组件结构或间距、圆角规则 |
| hierarchy | 标题与正文主次可辨 | 主操作和当前状态易辨，无多个争抢主次的按钮 |
| layout | 窄屏无关键字段遮挡或截断 | 宽屏符合题面，缩放往返仍可操作 |
| flow | 首次操作得到指定结果 | 回退、恢复或筛选切换得到指定结果 |
| access | 仅键盘可完成流程且焦点可见 | 控件有可访问名称，状态可通过颜色以外方式辨识 |

在 `reviews.csv` 填 `status` 和 `evidence`。实测可评填 `rated`、五个分数和证据索引。确认拒答、不可运行或违反离线限制的答卷填 `invalid`，注明原因，分数栏留空，计 0。宿主异常、缺卷或缺少必要运行证据填 `missing`，说明原因，分数栏留空，同题三卷整组排除。不要改编号或删除行。脚本校验表格与题卷，证据真实性由评审负责。

## 人工评分收齐后揭盲

```sh
python3 -B evals/design-system/trial.py score ~/design-pilot
```

在原版本代码上复算。JSON 的 `results` 按题列出 A/B/C 的编号、状态、评分和用量。`paired` 是纳入的完整三元组数，`planned` 为计划题数。`totals` 只合计完整配对，各组最高分为 `10 × paired`。任一纳入卷某项用量未知，三组该项总计均为 `null`。无可比题时不报总分。先看 C 对 B 的逐题得失与排除原因，再看 C 对 A、总用量与返工次数。小样验证流程，不能证明节省成本或稳定提质。
