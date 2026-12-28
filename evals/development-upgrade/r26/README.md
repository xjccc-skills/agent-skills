# R26 · 本机复核与单会话盲测

> 本页数字对应原版 R26。当前工作树重跑时 C 会读取 R28 入口。复核原批次请用 [R27 离线复评](../r27/README.md) 和 [R26 冻结指南](../r27/baseline/manifest.json)。

[已复评的 R25 实测](R25-RESULTS.md) · [逐组数字](R25-regrade.csv) · [R25 冻结清单](baseline/manifest.json) · [24 道新题](cases/) · [读页情境](routing26.py)

先核对历史成绩，再选一种测试规模。**快速复核**只发送材料有差异的第二份卷，适合找问题。**严格盲测**独立发送每一卷，适合比较正确率、返工率和 Token。工具能力另测。每个型号均可用同一套材料，宿主选择型号，评测器不按型号分支。

## 本地开始

在 PR #8 工作树中使用 Python 3.12 和标准库 SQLite。输出选仓库外的新目录。只有 `run` 和 `resume` 会向模型发题，可能消耗额度。下面是独立示例，按需选用，避免把试跑再计入正式结果。

```sh
cd evals/development-upgrade/r26
python3 -B -m unittest discover -p 'test_*.py'
python3 -B r26.py list --host ollama
python3 -B r26.py list --host codex
```

### 原答离线复评

使用原始 R25 封存目录或 `r25.py pack` 生成的 ZIP。将路径改成本机位置。如有首次封存时另存的根，可在每条命令后加 `--expect-root "$ROOT_HASH"`。没有外部根时仍核对包内清单。

```sh
python3 -B regrade25.py ~/fixed.zip --out ~/r26-regrade-fixed
python3 -B regrade25.py ~/local.zip --out ~/r26-regrade-local
python3 -B regrade25.py ~/impact.zip --out ~/r26-regrade-impact
```

程序在临时目录用仓库程序及十份冻结指南重建 R25 题面、签发和返工顺序。只读取旧答案，按原版及新版判据分别评分。输入不会被覆盖。新目录的 REPORT.md 与 comparison.csv 列出原答首末状态、失分、实际返工和原用量。原预检按当时的校验码判定。仅支持标准批次结构，单文件上限 32 MiB，总计 512 MiB。不得把本机原答、路径或私有 ZIP 提交到仓库。

### 快速复核与预算

选定宿主后，先用 `budget` 查看每型号首答数、返工与读页续答上限、首答指南字节。预算命令查询本机目录，不推断实际费用。下面先复测 R25 固定主批的六道题，再给出全库快速复核命令。可以把 HOST 改为 codex。

```sh
HOST=ollama
python3 -B r26.py budget --host "$HOST" --all --suite sample --both --quick --retry
python3 -B r26.py run --host "$HOST" --all --suite sample --both --quick --retry --out "$HOME/r26-$HOST-sample"
python3 -B r26.py run --host "$HOST" --all --suite all --both --quick --retry --out "$HOME/r26-$HOST-quick"
```

快速模式要求 `--both`。只在同一批、同型号、同题、同轮、同组内比较首答原文、元数据、工具菜单与正文。组别相同保证复查规则相同。完全相同时以固定卷为来源，另一格在 plan.json 中保留 `reuse_of`，不发请求、不复制回执、不重复计量。缺失来源不能靠引用补齐。快速报告按真实发卷的交集逐对比较，无实发配对时没有胜负结论。

### 严格三组对照

默认仅固定加载。加 `--both` 交替运行固定和按需，`--on-demand` 仅运行按需。默认按需策略为 `local`。使用与模型无关的可见题面规则，一次预载，无需额外选择会话。下列两个批次分别发卷和封存。

```sh
HOST=ollama
python3 -B r26.py budget --host "$HOST" --all --suite all --both --reader local --strict --retry
python3 -B r26.py run --host "$HOST" --all --suite all --both --reader local --strict --retry --out "$HOME/r26-$HOST-main"
python3 -B r26.py run --host "$HOST" --all --study impact --both --reader local --strict --retry --out "$HOME/r26-$HOST-impact"
```

- `--all` 遍历宿主列出的入口。别名可能重复计费。也可用 `--models m01 m02` 指定实际标识。Codex 支持 `--effort low` 等统一档位，目录中的带前缀别名在独立会话里可能不可用。Ollama 只用已有本机权重，逐段核对，16,384 上下文，默认每次尝试 2,048 输出预算，按需加 `--max-output 4096`。
- 默认每型号一轮、串行。用 `--jobs 2` 可并行不同型号，同一型号保持串行。主试验 `--repeats 3` 轮换三组位置，六轮覆盖正反顺序。贡献专项四轮轮换四个位置。重复轮次不增加独立题数。
- 无原生宿主的本机模型可用可信适配器或手工队列。适配器收到一个型号参数，标准输入为盲卷，标准输出只返回原答，每卷独立会话。手工按 queue.csv 逐卷把 papers 正文交给模型，原文回复写入对应 answers 路径。手工不返工，二者均不提供原生 Token 计量或工具预检。

```sh
python3 -B r26.py run --host command --program /path/to/adapter --models m01 m02 --suite all --both --retry --out ~/r26-command
python3 -B r26.py prepare --models m01 m02 --suite all --both --out ~/r26-manual
python3 -B r26.py score ~/r26-manual
```

### 同会话工具读页

独立预检保留原 12 个情境，新增 36 个，共 24 个不读、14 个单页、10 个双页。每题在两次独立会话中使用相同七页菜单。P 明确规定读哪些页或禁止读页，N 自行判断。整卷通过要求工具实读集合、页末本批校验码和交卷格式同时正确。校验码不会写入首答题面。预检不返工，也不计入开发正确率。

```sh
HOST=ollama
python3 -B r26.py run --host "$HOST" --all --study probe --tasks read1 read2 read9 --out "$HOME/r26-$HOST-smoke"
python3 -B r26.py run --host "$HOST" --all --study probe --out "$HOME/r26-$HOST-probe"
```

先看每型号的 P 组、宿主事件及截断，再审查 N 组精确率、召回率和无须读页却加载的次数。24 个零读情境中一次误选约占 4.17%。P 失败时先查宿主、格式与输出预算，零次工具调用不能证明能力。以下示例只给已核实的实际标识发题。若所有入口均适用可换为 `--all`。不自动降级或按结果补跑。

```sh
python3 -B r26.py run --host ollama --models m01 --suite all --both --reader tool --max-output 4096 --retry --out ~/r26-tool-main
python3 -B r26.py run --host ollama --models m01 --study impact --both --reader tool --max-output 4096 --retry --out ~/r26-tool-impact
```

开发题的 tool 先预载明显相关页，再把至多两个可能相关且尚未加载的页传给工具。没有候选页就直接作答。有候选时只允许一次 `read_guides`，同一会话带回正文后完成回答。Ollama 续答共用输出预算，Codex 保留原生事件和读页日志核验。无关页、重复读页、跨技能移除边界的读取均不可用。首答没有专门的选页推理。返工是独立的修复尝试，复用先前材料，不再给工具。

## 题库与分组

| 选择 | 内容 | 严格双模式每型号单轮 |
|---|---|---:|
| `--suite original` | [原六题](../r22/cases/)沿用 [R23 转换](../r23/grading23.py) | 36 |
| `--suite previous` | [R24 新增 24 题](../r24/cases/) | 144 |
| `--suite plus` | [R25 新增 24 题](../r25/cases/) | 144 |
| `--suite retest` | 以上原 54 题，主试验默认 | 324 |
| `--suite sample` | R25 固定主批同六题，属于 plus | 36 |
| `--suite full` | [R26 新增 24 题](cases/) | 144 |
| `--suite all` | 原 54 题和新增 24 题分层统计 | 468 |
| `--study impact` | 12 题逐个移除，四组 | 96 |
| `--study probe` | 48 个读页情境，仅 P、N | 96 |

全库严格主试验、默认贡献专项和完整预检合计每型号每轮 660 卷。开发卷启用一次返工时，上限为 1,224 次作答尝试，另计工具续答。快速模式用 local 时主试验 238 卷、贡献 51 卷，用 tool 时分别 288、60 卷。比例仅适用于本版材料。预检始终独立发卷。

| 主试验 | 固定加载 | 单会话按需 |
|---|---|---|
| A | 仅公共题面 | 相同题面，无指南 |
| B | 冻结 R25 入口和预定专题 | 同版入口，按题面匹配 |
| C | 当前 R26 入口和预定专题 | 同版入口，按题面匹配 |

入口按任务职责预先分配，固定专题按预设目标选择。按需只读请求的可见部分，规则不读取题号、目标集或评分结果。78 题中规则预载与目标完全一致 76 题。plus-money3 的 limits 和 plus-async2 的 recovery 仅作为工具候选。八道简单题不挂工具。B、C 各有 27 道开发题可补读。固定模式下每组 78 题首答指南从 B 的 350,060 降到 C 的 341,688 字节。C 规则预载为 338,862 字节，工具菜单、返回正文以及宿主包装另计。字节不能换算为实测 Token。

贡献专项以 C 全部入口为对照，D 去掉交付，R 去掉审查，T 去掉团队，同时移除其预载、可读页和复查材料。保留 [R25 六题](../r25/materials25.py)，再加 next-review2、next-async2、next-proof1、next-repo1、next-proof3、next-simple1，含应拦与应放。主批和贡献批分别统计。用 `--tasks` 可自选子集。测到的是整份技能及资料的边际影响，未验证客户端自动发现、真实团队并行或生产交付。

## 本轮新题

题目使用 `next-` 前缀，旧题面保持不变。每类四题，共 36 个公开和 128 个独立检查。题面和判据公开，盲测依靠隔离作答环境，不能把仓库、顺序表、答案或分组信息交给答题者。模型可能从指南内容猜到组别。

| 类型 | 依序为 1 至 4 | 重点 |
|---|---|---|
| next-review | [通讯录别名与私有记录](cases/review1.md) · [批量切片的末尾与试算](cases/review2.md) · [断线后到达的异步回执](cases/review3.md) · [预览列表的排序与计权](cases/review4.md) | 单改与联合改动、旧缺陷、拒绝后的副作用 |
| next-money | [正负款项的偶数舍入](cases/money1.md) · [跨精度对账中的零值](cases/money2.md) · [分档定价跨越额度](cases/money3.md) · [按万分比分账时的尾差回滚](cases/money4.md) | 精确舍入、零值、分档、冲销及极大值 |
| next-async | [抢占与撤销异步租约](cases/async1.md) · [异步日志的断点恢复](cases/async2.md) · [双通道并发授权回放](cases/async3.md) · [并发分片恢复的连续窗口](cases/async4.md) | 迟到、撤销、恢复、乱序和边界 |
| next-repo | [返箱批号的去重交接](cases/repo1.md) · [传感记录的逐次位移](cases/repo2.md) · [双工位的耗材统计](cases/repo3.md) · [扫码点数的最高记录](cases/repo4.md) | 三文件在临时目录内写入和回读，各端独立验收后联调 |
| next-proof | [装订册目录交付](cases/proof1.md) · [结算凭单导出验收](cases/proof2.md) · [编号清单与空报告](cases/proof3.md) · [车站标牌交付复查](cases/proof4.md) | 回执时序、缺件、内容不同、合法空文件与正确放行 |
| next-simple | [笔记标签的错字](cases/simple1.md) · [座位牌的稳定顺序](cases/simple2.md) · [入场提示的字形](cases/simple3.md) · [书签行首和行尾的空格](cases/simple4.md) | 无需编辑与只改一处的对照 |

## 评分与恢复

1. 预先确定题库、型号、轮次、加载策略和预算。每卷开新会话，仅给匿名题面。先核查 REPORT.md 的提交、工作树、请求标识、宿主版本和计划摘要。严格配对按型号、题目、轮次取全组，同批双模式分别需要主试验六卷、贡献八卷，预检两卷。宿主错误或缺卷排除该组，仍进入全量统计。无效与截断按失败保留。
2. 先看首答、最终通过、误放行和完成误报，再比较返工、每份通过的成本和读页。全部判据通过才算整卷正确，自报 ready 仅作诊断。审查标签或样本集合双向取差，联合组同样计数。次序和重复按题目契约严格验收，不重复计入集合差。R25 的三道金额和两道异步题已增加极值检查。
3. 开启 `--retry` 时，仅格式或公开项失败可返工一次，提供原题、截取的原答、公开反馈及允许的复查材料。隐藏失分不触发返工。末次为准。返工率 `retry_rate` 与 `dev_retry_rate` 都按已发首答，另列按计划卷计算的 `planned_retry_rate`。未开启返工时比率留空。
4. Token 采用宿主输入和输出，缓存及推理子项不重复计费。完整总量含返工，缺数留空。每份通过成本用总量除以通过数。另报有完整计量的尝试、工具续答中断或计量不全的已知分段，不能把部分计量当成总费用。
5. 选页只诊断开发行为。分别看预载、工具返回、精确命中页次除以所选页次、命中除以可用目标页次、无须读却加载的比例。移除组的不可用目标单列。工具实际提供数等于已读、跳过、未核实之和，缺失首答单列。不同读页策略不得混算。

| 输出 | 复核内容 |
|---|---|
| REPORT.md | 中文结果、分型号计量、失分、宿主诊断、复用关系 |
| summary.csv | 逐卷首末答案的检查结果、页次、失败、时长和用量 |
| totals.csv | 全量任务，保留缺卷与异常 |
| breakdown.csv | 按题库、型号、题类、题目、轮次及顺序拆分 |
| comparison.csv | 右组相对左组的首答与末次胜负、不同题数、返工与 Token 差 |
| plan.json、manifest.json | 计划、程序和材料摘要、签发与封存记录，主持人私存 |

每卷先写签发标志，再原子保存回执。停止后用 progress 查看各型号进度。未封存批次用原宿主、相同目录和权重续跑，已签发但没有回执的请求保留缺卷，避免重复计费。命令宿主还需相同的 `--program`。完成后单独保存首次输出的 Record root。pack 在旁边新建 ZIP，解压到新目录，用本批代码和独立保存的根复算。

```sh
python3 -B r26.py progress ~/r26-ollama-main
python3 -B r26.py resume --host ollama --out ~/r26-ollama-main
python3 -B r26.py score ~/r26-ollama-main
python3 -B r26.py pack ~/r26-ollama-main
python3 -B r26.py score ~/r26-restored --expect-root "$ROOT_HASH"
```

开发试验退出 0 表示收齐可评分答卷，不保证答对。宿主错误、缺卷、无效或截断返回 1，预检 P 未全部通过也返回 1。请保留未配对和失败数据。原状复算请用对应提交，改变评测源码或指南会使批次校验失败。

## 交付工具兼容性

[证据校验](../../../development-delivery/skills/development-delivery/references/evidence-gate.md)从 JSON 源文本保留十进制精度，含小数的旧计划需重新采集回执。TypeScript 标量编辑仅预处理匹配的单个声明，完整语法和执行限制仍由受控宿主检查。
