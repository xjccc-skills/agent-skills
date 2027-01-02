# Design System 三组盲测

**已有 D7 原答请先看 [D7.1 离线复核](D7.1.md)。** 三套原卷可以一次重放，保留旧分、缺测和原图评审票，不调用模型。

**本地全型号测试从 [D7 快速开始](D7.md) 进入。** 先读 [D6 实测](D6-results.md)。D7 默认选取 20 道回归题和 4 道产品题，另外 2 道保留题单独运行。D7、D7-check、D7-review 分别检查短入口与按需专项、状态自检优先、视觉自检优先。生成、人工评分和模型评审独立报告，量表对照复用同一批截图。

**复现旧实验请查看 [D6 指南](D6.md)。** 先看 [D5 实测与视觉抽样](D5-results.md)，再用 `bench.py recheck` 预检并复算原答。已有模型评审回执时可用 `judge.py review` 离线重建原图复核清单。`--suite D6` 按任务选读双角色材料，`--suite D6-full` 保留角色全文。两版均支持 `--set original`、`--set new` 和 `--set all`，分别选择原五题、新十五题或全部二十题。生成和模型视觉评审均支持 `--all --exclude 型号`。

以下示例保留默认 D3 五题的分组和预算。D4、D5、D6 的 A、B 含义与 D3 不同，详见 [D4 分组](D4.md)、[D5 分组](D5.md#三组和题面)和 [D6 改动](D6.md#d6-的五项改动)。每批另建目录，已发批次回原提交续跑。更早的原答见[离线复查](#复查-d2-与-d3-原答)。

用同一组离线 Web 原型，比较指导材料对界面和交互的影响。默认每个模型每轮 5 题、15 份首答，最多 30 张截图。可用 [bench.py](bench.py) 逐个型号批跑、截图和评分。视觉效果可以交给[图文模型](#模型自动视觉盲评)或人工独立评审。

| 组 | 默认 D3 随卷材料 |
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
| [itinerary](cases/itinerary.md) | 响应式布局 | 表单校验、跨尺寸保留草稿、保存与撤销 |

D3 把行程编辑纳入默认题，覆盖草稿和保存值的区别。五题的自动 A、B 卷和 [D2](https://github.com/xjccc-skills/agent-skills/tree/56e129a98eac450cd6a6c4e2590460d00188126f) 逐字节一致。C 只加入口与对应指南的两段 `Screen decisions`，按任务分别强调图文层次、列表选中、键盘焦点、数字排版和编辑恢复。原四题合计增加 2,859 个 UTF-8 字节，D2 为 3,065 字节。每题增量见私有 `plan.json` 的 `materials`。实际 Token 以回执为准。新旧检查有变化，先看同批次的 C 对 B，再用[旧答卷复查](#复查-d2-与-d3-原答)区分规则变化。

只评测浏览器页面。不能据此推断原生应用表现、宿主自动加载或团队委派效果。附加材料由[配卷器](trial.py)预先选定。模型可能从文字推测组别，评审应看不到发题内容和分组。

## 在独立工作区跑一次

从本分支的干净副本根目录操作，使用 Python 3.12、Chrome、中文字体和独立虚拟环境。为保持 D2–D7 试卷可复现，配卷器读取[固定角色材料](fixtures/roles/)，内容与提交 `b574e61` 的前端实现、界面审查指南逐字节一致。无需安装插件、修改全局设置或切换正在调优的工作区。每批使用新的仓库外目录。下面先验证浏览器和本机目录，不请求模型生成内容。

```sh
python3 -m venv ~/design-bench-venv
source ~/design-bench-venv/bin/activate
python3 -m pip install playwright==1.56.0
python3 -B evals/design-system/bench.py demo --out ~/design-d3-demo
python3 -B evals/design-system/bench.py list --host codex
python3 -B evals/design-system/bench.py run --host codex --all --out ~/design-d3 --dry-run
```

`demo` 给各组使用同一份[合成样例](fixtures/)，用于检查 15 卷、30 张截图和报告能否生成。样例分数不代表模型表现。没有系统 Chrome 时可在虚拟环境执行 `python3 -m playwright install chromium`，在 `demo` 和 `run` 命令加 `--browser chromium`。需要浏览器沙箱可用的普通用户环境。

## 自动批测

只有 `bench.py run` 和 `resume` 去掉 `--dry-run` 后才会发题。每款型号每轮每题 3 个独立会话，保留首答。先预览名单、题目、推理档位与调用次数。预览不启动浏览器、不建批次目录。正式执行可用 `--max-requests` 限制本次新签发的请求数。超过上限时整批不发。此上限不统计客户端内部重试，也不限制 Token 或账单。

下面每条命令都独立执行，按需选一条。以 9 个生成型号为例，全部五题共 135 次请求、最多 270 张初始截图。第二条只跑旧四题，第三条只测行程。型号数量变化时先按预览调整上限或用 `--models` 点名。

```sh
python3 -B evals/design-system/bench.py run --host codex --all --max-requests 135 --out ~/design-d3
python3 -B evals/design-system/bench.py run --host codex --all --tasks album inbox tasks stock --max-requests 108 --out ~/design-d3-four
python3 -B evals/design-system/bench.py run --host codex --all --tasks itinerary --max-requests 27 --out ~/design-d3-form
python3 -B evals/design-system/bench.py run --host ollama --all --out ~/design-d3-ollama
python3 -B evals/design-system/bench.py run --host command --program /path/to/adapter --models m01 m02 --out ~/design-d3-custom
```

- **Codex** 生成和评审都用 `codex debug models --bundled` 的公开、支持 API 条目，评委还要声明图文输入能力。内置目录避开用户自定义清单，可能缺少动态新增型号，也不能保证账号有权限。两端均默认 `medium`。混合型号可选 `--effort auto`，由客户端采用各自默认值。严格同档对照请指定所有入选型号都支持的档位。预览和正式派发均检查所选型号明确声明的档位。旧客户端未声明时不代为推断。独立只读临时会话忽略用户配置，沿用 CLI 登录和环境，可能远程推理。只容许回合前已知的 Code Mode 禁用提示，其他未知提示、重连、工具活动或不完整回执均排除。自定义路由请先检查实际客户端，必要时用命令适配器生成。
- **Ollama** 只连本机 `127.0.0.1:11434`，按本机清单、能力和权重摘要筛选，排除标识为云端、远程或非文本生成的条目，不下载权重。建议使用空闲且禁用云端的服务。温度 0，上下文 32768，输出上限 16384，请求后卸载模型。先核对实际可用内存及上下文能否容纳最长题面与答卷。无法识别宿主静默截短的输入，应单列检查。
- **自定义命令** 只选自己信任的可执行程序。每卷从空目录启动，唯一参数为型号，从标准输入取 UTF-8 题面，标准输出只写原答，失败返回非零。适配器负责会话隔离、参数稳定、禁用工具并识别截断。脚本逐次核对程序摘要，不推算 Token。

可用 `--models 型号1 型号2` 代替 `--all` 选择清单子集，`--tasks album stock` 选题，`--repeats 3` 设轮数，`--timeout 600` 设客户端超时秒数。默认串行，可用 `--jobs 2` 并行两个型号，同型号串行。每个型号、每道题随机错开发卷顺序，三轮中各组在三个位置各出现一次，六轮覆盖六种顺序。发给模型的只有随卷文字。每组末尾统一追加[控件标记约定](page_checks.py)，不含组号、测试代码、示例答案或其他模型回复。

### 暂停与续跑

生成和模型盲评都默认启用两条规则。每次命令重新计数，可用 `--pause-errors` 和 `--pause-invalid` 调整，单项设为 0 关闭该规则。

- 整批连续 2 次请求或浏览器检查失败，暂停后续签发。并行时单个型号连续 2 次失败也暂停整批。已发请求可以完成。
- 同一型号连续 3 份无效输出，暂停该型号，继续其余型号。包括截断、无效 HTML、违反离线约束或不合规的视觉评分。有效的零分页面照常计分。
- 暂停会保留阶段报告和未发数量。先查明原因，再[预览并续跑](#中断和离线复算)。视觉评审在原命令加 `--resume --dry-run` 预览，去掉 `--dry-run` 继续。不要同时运行两份续跑命令。

## 模型自动视觉盲评

[judge.py](judge.py) 要求同一批次的 `plan.json`、`summary.json`、`scores.csv`、`visual-evidence.json` 和 `shots/`。支持 D7 系列、D6、D6-full、D5、D5-full、D4、D4-lite、D3、冻结的 D2/D3 及离线复查目录。默认串行，可用 `--jobs 3` 并行评审不同页面，同页评委分轮派发。单独评审不生成页面或启动浏览器。自动交互分、模型视觉分和人工视觉分分别报告。

打包、揭盲和模型盲评核对配置摘要、作者、编号、题目、轮次、分组、逐项计分和截图。新图版绑定计划、汇总和逐卷明细，不能跨套卷或跨复算结果套用旧评分。旧 D2/D3 图版仅绑定分组和截图，须能从冻结摘要重建原计划。已有旧人工评分请回原提交揭盲，或用本版 `pack` 导出新表重新盲评。评委收图前另查尺寸、PNG 图块和图版摘要，未解码像素。

### 先估算

以下命令只检查候选与已有批次，不请求推理。默认宿主为 Ollama。评委与作者可使用不同宿主。

```sh
python3 -B evals/design-system/judge.py list --host ollama
python3 -B evals/design-system/judge.py run ~/design-d3 --host ollama --panel quick --dry-run
python3 -B evals/design-system/judge.py list --host codex
python3 -B evals/design-system/judge.py run ~/design-d3 --host codex --panel standard --dry-run
```

每位评委每份答卷一次双图请求。按名称排序并去重后选择固定名单，候选不足时使用实际人数。每个作者仅派发三卷均有双图的组合。排除同名自评，Ollama 还排除可核对的同权重别名。无法核对的别名请人工排查。下表假设 9 个型号各跑一轮，截图完整，评委来自相同的 9 个型号。每位评委在五题中评其余 8 个型号，共 120 次。以实际预览为准。

| 选项 | 入选评委 | 原四题 | 默认五题 |
| --- | ---: | ---: | ---: |
| `--panel quick` | 3 | 288 | 360 |
| `--panel standard`（默认） | 4 | 384 | 480 |
| `--panel full` 或 `--all` | 9 | 864 | 1,080 |

也可用 `--models 型号1 型号2` 自选，不能同时指定档位。一个评委恰好与作者同名时，该作者整组缺评。小档位的名单固定，建议先看复核提示，关键结论再换名单复验。

### 开始评审

先检查图片是否含署名或私人信息，按预览选择一条执行。以下命令消耗算力或额度。评审的 `--max-requests` 限制整批总计划，续跑沿用同一上限。Ollama 只直连本机回环地址，建议关闭云端功能。Codex 可能发送图片到远端，需显式同意 `--allow-remote`。

```sh
python3 -B evals/design-system/judge.py run ~/design-d3 --host ollama --panel quick --max-requests 360
python3 -B evals/design-system/judge.py run ~/design-d3 --host codex --panel standard --allow-remote --max-requests 480
```

- 每次用独立会话，只附统一量表和一对截图。评委收不到分组、作者、原答、自动分或人工评分。要求层次、排版、留白、配色、一致性各给 0–2 分，分别写出两张图的可见依据。图中文字可能干扰判断，建议抽查分歧较大的样本。
- 超时、工具调用、截断、格式不符或缺少依据记为缺评。每个作者、题目和轮次只采用评齐三卷的共同评委，先对每项取评委均值，再按完整组合等权汇总。报告展示 C 相对 B 的均分差、分歧与逐图依据。缺少共同评委时排除整组，真实零分保留。
- 本机派发前校验交互分，评委始终只收到量表和双图。报告标出共同评委不足 2 位、评委对同一对照的偏好相反、视觉均分至少 9 分且交互低于 6 分的样本。点击条目复核原图，标记不改变成绩。另列至少两位共同评委的子集（`multi_judge`），检查方向是否依赖单评委样本。
- 默认在批次的 `judges/` 内保存截图副本和独立结果。打开 `judge-report.html`，或将 `judge-results.zip` 用于复核。包内包括揭盲报告、`judge-summary.json`、评委评分依据和配套截图，不能发给待评人员。原有 `blind.zip`、`results.zip` 和人工表格保持不变。
- 中断后确认原进程已停止，在原命令末尾加 `--resume`。仅派发未签发请求，失败、超时或回执丢失均不重发。续跑沿用原评委，新增候选不会扩大名单。原评委、图版、交互分、档位或客户端变化会停止续跑。缺评或无完整配对时仍输出已完成的报告并返回非零。换评委或新开评审使用 `--out ~/design-d3-panel2` 指定新目录，会重新计费。请保留原目录。

### 离线复核视觉分

在 [D6 指南](D6.md)中查看复核原图的命令、目录和检查条件。当前视觉报告保留原交互评分器、图版来源和双图量表。复核清单可定位共同评委不足、偏好相反、同页总分极差至少 2 分、视觉与交互一高一低或增减方向相反的样本。清单不改变分数。

## 复查 D2 与 D3 原答

需要 [D2 的 56e129a](https://github.com/xjccc-skills/agent-skills/tree/56e129a98eac450cd6a6c4e2590460d00188126f) 或 [D3 的 9b3e8a6](https://github.com/xjccc-skills/agent-skills/tree/9b3e8a6b4521c45581b26617ee650c00ff4a3f51) 生成的原始批次及同版浏览器、相同字体环境。保存好原来的 `plan.json`、`papers/`、`issued/`、`answers/`、`receipts/`，静态报告包无法重放交互。更换为实际路径后运行下列命令，无需推理。

```sh
python3 -B evals/design-system/bench.py recheck ~/design-d2 --out ~/design-d2-recheck
python3 -B evals/design-system/bench.py recheck ~/design-d3 --out ~/design-d3-recheck
```

- 依照 [D2](d2-reference.json) 或 [D3](d3-reference.json) 版本摘要验证原脚本、试卷、分组和回执。仅在新目录重绘，原目录保持不变。按相同匿名编号比较新旧 `scores.csv`。复查报告记录原始 `paper_suite`、当前 `suite=D3` 和 `recheck=true`。这批原答只能反映判分变化，检验 D4 需要新发卷。
- 可直接对原截图或复查后的截图另开评审，指定新的 `--out`。已有旧版生成与评审任务要回原提交续跑，复查目录不能派发生成请求。新评审独立计费。

## 人工视觉盲评与离线打包

收齐答卷后，可以先在本机离线打包。浏览器与宿主均无需启动。两个 ZIP 生成在批次目录，重复执行会刷新压缩包，不会发送或上传文件。

```sh
python3 -B evals/design-system/bench.py pack ~/design-d3
```

1. 先检查页面是否出现署名。只把 `blind.zip` 交给评审，解压后打开 `blind.html`，按匿名编号查看两种尺寸的原图。压缩包内含空白 `visual.csv`，会清除文件时间和原发卷顺序。
2. 保留前三列编号、题目、图版。层次、排版、留白、配色、一致性各给 0–2 分，并在依据栏写下可见细节。未评保持评分和依据六栏空白。只用截图评视觉表现，交互请看自动报告。
3. 将评好的 `visual.csv` 放回同一批次。执行下方命令揭盲。仅同一型号、题目、轮次的三份都有截图、分数和证据时才纳入视觉对比。评分不计入自动分。空表不产生有效视觉分。

```sh
python3 -B evals/design-system/bench.py visual ~/design-d3
```

评审过程中不要重跑 `score`。视觉表与图片内容绑定，发现图版、编号或分组变化后停止揭盲。已有视觉评分或揭盲报告时，`score` 和 `resume` 会在重绘或发题前停止。确需重跑时保留原目录，复制整批文件，在副本中移出 `visual.csv`、`visual-evidence.json`、`visual-report.html` 和 `visual-summary.json` 后再复算。请勿继续使用旧的压缩包或报告。

| 批次中的文件 | 用途 |
| --- | --- |
| `blind.zip` | 匿名页面、空白评分表、配套截图。 |
| `results.zip` | 已揭盲的自动报告、明细、汇总和配套截图，不含原答、回执或视觉评分。单发 HTML 无法显示相对路径引用的图片。 |
| `visual-report.html` 与 `visual-summary.json` | 独立视觉分、各维度均分和配对数，展开报告核对评分依据和原图。 |
| `report.html` | 本地打开，按全部配对、题目和模型查看满分卷、低于 6 分的卷数、总分、均分、对 B 的增减和胜平负、请求耗时与 Token。展开每题对照三组原图和失分项。 |
| `scores.csv` 与 `summary.json` | 逐卷状态、检查项、复核线索和配对资格。汇总包含 `overall`、`cases` 和 `models`。 |
| `plan.json`、`papers/`、`issued/`、`dispatch.json`、`receipts/`、`answers/` | 主持人私有，保留计划、题面、签发标记、回执及原答文本。不要把批次目录放入版本库。 |

[自动检查](page_checks.py)每题 10 项，每项 1 分，覆盖两种尺寸的字段和布局、变量声明与实际呈色、点击、键盘与状态恢复。两个视口分别首次打开，窄屏直接操作，缩放往返单独验证。待办检查实际键盘焦点与关联标签，库存的筛选和搜索各等待最多约 850 毫秒。库存状态采用有限词组匹配，请复核未识别或有歧义的表述。控件缺少标记、标记重复、按键不可达或前置交互未成立时，先看逐卷复核线索。一次操作失败可影响多项，不能把每个失分都当成独立设计缺陷。计算色一致无法证明样式引用链。请单独评审美观度和层次感，自动分与下方人工量表分开看。

行程在原流程恢复第二站后补测空值、混合字符、9 字拒绝与 1、8 字保存，计入原过长值校验的 1 分。若状态未恢复，保留原项结果并提示未能补测。库存关闭筛选后再搜「胶」，未单独命中封箱胶仅提示复核。逐列数字对齐和操作后美观度仍需另查，初始双图不覆盖这些交互状态。

**交付成功率**为可评卷数除以计划卷数，暂停时包含未签发卷。**页面交互**只比较同型号、同题、同轮双方均可评的页面，可评的 0 分保留。JSON 的 `page_quality` 记录配对数、均差和胜平负。没有可比页面时不估计。**每份可评页成本**按组分别统计所有已签发请求的 Token 和耗时，含失败与无效卷。某项记录不全或没有可评页时，该项单页成本留空。

**交付分**要求同型号、同题、同轮成套比较。截断、不符合交卷格式或检测到违反离线限制按无效卷计 0 分。宿主异常、缺少回执、浏览器超时或证据不足记缺测，三卷整组排除。任一纳入卷用量不全，三组该项总计均留空。均分差和胜平负以 B 为基准，优先看 C 相对 B 是否有改进，结合缺测率和原图判断。请求耗时含客户端启动，不含截图与评分。

报告另列可用两卷均差和全计划缺测范围。原三卷汇总与 CSV 的 `paired` 保持原义。JSON 的 `contrasts` 按对照列出完整三卷均差、可用两卷数与均差、仅因第三卷缺测排除数、全计划上下界。无效卷固定为 0，只有缺测分可在 0 至 10 之间变化。范围表示现有证据能支持的极端值，不能当成置信区间。

## 中断和离线复算

```sh
python3 -B evals/design-system/bench.py resume --host codex --out ~/design-d3 --dry-run
python3 -B evals/design-system/bench.py resume --host codex --out ~/design-d3 --max-requests 135
python3 -B evals/design-system/bench.py score ~/design-d3
```

- 发题前先渲染相册样例。预检失败不会派卷。中断后先确认原进程已停止。仅对本人保管的完整批次执行 `resume`，命令模式需重新指定原 `--program`。只继续未签发卷，已签发卷即使中断也不重发。不要删除失败记录。
- `score` 用当前批次原答重新渲染和生成报告，无需模型或宿主。使用原代码、同版浏览器和相同字体环境。校验发现漂移时停止，不要采用旧报告。校验用于发现意外修改，不能认证宿主。退出码 0 表示全部可评，出现无效卷或缺测时仍生成报告并返回非零。
- [渲染器](render_page.py)将答卷视为不可信输入。每卷单独启动无头浏览器，开启沙箱，使用全新离线上下文和内容安全策略，在拦截的临时页面运行内联脚本，限制每卷渲染时间。只把截图放入报告，原答以文本保存。浏览器隔离有边界，建议使用低权限、无私人文件的独立环境。不要在日常浏览器直接执行原答。
- 开发者可运行 `python3 -B -m unittest discover -s evals/design-system -p 'browser_*.py'` 复核系统 Chrome、截图尺寸、报告加载、空页面与外部资源处理。此项只使用仓库内样例。

## 手工配卷与收卷

不支持自动调用的客户端可以继续用 [trial.py](trial.py)。只需要 Python 3.12 标准库，脚本不执行答卷。每轮、每型号使用单独的新目录。记录提交号、客户端、型号、推理设置、上下文、预算与浏览器环境。手工卷不含自动检查标记要求，不与自动卷合并统计。

```sh
python3 -B -m unittest discover -s evals/design-system -p 'test_*.py'
python3 -B evals/design-system/trial.py prepare ~/design-pilot --suite D4-lite
```

1. 主持人保管 `suite.txt`、`private.txt`、题卷和用量。按 `usage.csv` 的随机顺序开独立会话，关闭自动技能、项目记忆和外部工具。每次只发送 `papers/<id>.md` 的完整正文。保留原答和请求回执，确认没有截断或串卷。输入被宿主截断时记为缺测，完整输入下输出超预算导致无法运行的提交按无效卷处理。
2. 建议首轮只收首答。如预先选择允许返工，主持人只在有明确题面要求未满足时追加一次固定请求「请重新核对原题和实现，修正遗漏，交付完整 HTML。」保留首末两份，统一评末答，不择优。用量含两次请求。每卷 `tokens` 填宿主报告的输入加输出，`seconds` 填总等待整秒，`rework` 填 0 或 1。缺测或部分回执缺失的对应栏留空。
3. 将匿名 HTML、五份公共题面和空白 `reviews.csv` 交给独立评审，只用编号关联。用与日常浏览隔离、无凭据、无网络、无宿主文件访问权的环境检视候选。拒绝有外部依赖或不安全的提交。每卷保存两个指定视口的实际截图，逐步执行题面操作，另存操作记录、关键状态和扣分原因。不要凭截图推断交互。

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
