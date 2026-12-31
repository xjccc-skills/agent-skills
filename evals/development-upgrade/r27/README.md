# R27 · 四级单会话加载与本地盲测

> 本页统计对应 [62814ed](https://github.com/xjccc-skills/agent-skills/tree/62814ed3fb3f8a44421e55352354642915a2e8af)。在当前工作树运行旧脚本时 C 会读到更新的指南。请用 [R28](../r28/README.md) 对比冻结的 R27 与新版本，原批次复算方法见[实测记录](../r28/R27-RESULTS.md)。

[上轮实测与 564 份原答复评](R26-RESULTS.md) · [分组数据](R26-regrade.csv) · [冻结指南](baseline/manifest.json) · [新题](cases/) · [读页情境](routing27.py)

先用 6 题快速复核，按预算选择是否扩大到严格盲测。**同一批次各型号使用相同题面、评分和预算策略。** 目录由宿主提供，程序不根据型号分支。仅 `run` 和 `resume` 会发题，可能消耗额度。以下命令在 PR #8 工作树上运行，使用 Python 3.12 和标准库 SQLite。各输出路径都要在仓库外且尚不存在。

## 快速开始

```sh
cd evals/development-upgrade/r27
python3 -B -m unittest discover -p 'test_*.py'
python3 -B r27.py routes
HOST=ollama
python3 -B r27.py list --host "$HOST"
python3 -B r27.py budget --host "$HOST" --all --suite focus --both --quick --retry
python3 -B r27.py run --host "$HOST" --all --suite focus --both --quick --retry --out "$HOME/r27-$HOST-focus"
```

可把 HOST 换成 codex。每型号首答 24 卷，最多 24 次返工。focus 选择 plus-money2、new-review2、plus-review3、next-simple1、hard-async1 和 eng5，覆盖上轮最贵的返工、两项隐藏失分、轻量请求、状态与真实迁移。该批次不测试原生工具。用 `--suite sample` 重跑 R26 实测的六道样本。两者均为正题子集，分开保存，避免重复计入主试验。

全库快速复核可替换为 `--suite all` 并更换输出目录。快速模式只在同一型号、题目、轮次和组内按首答全文、元数据、工具菜单与正文精确去重。保留固定卷为来源，按需卷以 `reuse_of` 标出。引用卷不发题、不占用量、不补齐配对。报告只比较实际发卷的交集，不能当作完整独立样本。正式比较使用 `--strict`。

## 离线复评

保留四个原封存 ZIP 的文件名 sample.zip、new.zip、prior.zip、contribution.zip，放在同一目录。已公布数据可直接查看 [R26-regrade.csv](R26-regrade.csv)。以下两种复现方式任选。

```sh
python3 -B regrade26.py --published-dir "$HOME/R26" --out "$HOME/r27-regrade"
python3 -B regrade26.py "$HOME/R26/sample.zip" --out "$HOME/r27-sample-only" --expect-root "$ROOT_HASH"
```

整批模式校验四个压缩包摘要和四个记录根。单包模式接受 ZIP 或封存目录，ROOT_HASH 为首次封存时另外留存的记录根，省略 `--expect-root` 时仅验证内部一致性。隔离目录仅执行仓库内的程序。恢复 R26 材料，由旧流程决定实际发生过的读页与返工，再用两版判据分别评首答和末答。不会补答、改卷或重新分摊旧 Token。生成本地 REPORT.md、逐卷 comparison.csv 和脱敏 R26-regrade.csv。所有原答、计划、逐卷数据、回执和 ZIP 均留在本机。

## 正式三组盲测

```sh
HOST=ollama
python3 -B r27.py budget --host "$HOST" --all --suite all --both --strict --reader local --retry
python3 -B r27.py run --host "$HOST" --all --suite all --both --strict --reader local --retry --out "$HOME/r27-$HOST-main"
python3 -B r27.py run --host "$HOST" --all --study impact --both --strict --reader local --retry --out "$HOME/r27-$HOST-impact"
```

每卷新会话，只发送匿名材料。主持人私存计划和组别，答卷可见指南内容。实验测量材料的作用，无法隐藏指南本身。默认单轮串行，主批加 `--repeats 3` 轮换 A/B/C 位置，六轮覆盖正反顺序。贡献专项四轮轮换四个位置。不同型号可用 `--jobs 2` 并行，同一型号仍串行。轮次和别名不增加不同题数。

| 主试验 | 固定加载 | 按需加载 |
|---|---|---|
| A | 公共题面 | 相同题面 |
| B | 冻结 R26 完整职责入口与指定专题 | R26 入口和原版可见文字匹配 |
| C | R27 完整职责入口与指定专题 | R27 四级选择、短入口和相关专题 |

`--both` 在同一批交替两种加载。单独测试时，默认固定，`--on-demand` 仅按需。B 的三个入口和七个专题取自 [de99871](baseline/manifest.json)，旧 78 题 A、B 的首答与原版 A、C 逐卷核对。C 的三个入口和复查页有更新。固定对照帮助判断指南改写的影响。按需对照还包含入口截取、职责和专题选择的影响。

### 四级加载

[可见文字规则](routing27.py)只读取请求开头的说明，不用题号、目标集、原答或评分。依据实际风险升级，忽略背景、示例和代码块。宿主无需先发一次选页请求。在一次作答内复用已读材料。集成验证、授权与交付审查不因省略材料而取消。

| 级别 | 本库题数 | 按需主批 C 实发材料 |
|---|---:|---|
| L0 | 4 | 事实核对、机械文本处理，仅公共题面 |
| L1 | 4 | 局部修改，交付短入口 |
| L2 | 82 | 审查、金额、权限、状态、恢复、放行等，按工作选择入口与专题 |
| L3 | 24 | 明确要求团队或独立工作可并行，三个入口与相关专题，先分端再联合验证 |

短入口取各 SKILL.md 的首个二级标题之前，三份合计 2,650 字节，完整入口 4,831 字节。固定和按需都采用同一份专题原文。普通宿主是否支持截取、自动发现或真实协作，需在相应客户端验证。下表为单型号单轮首答指南 UTF-8 字节，不含公共题面、工具包装、续答或返工。

| 范围 | B 固定 | B 按需 | C 固定 | C 按需 |
|---|---:|---:|---:|---:|
| 原 78 题 | 341,688 | 338,862 | 336,266 | 222,162 |
| 全部 114 题 | 514,398 | 511,572 | 505,580 | 336,648 |

全库 C 按需比 C 固定少 33.41%，比 B 按需少 34.19%。字节不能按比例折算 Token，输入用量、正确率和返工变化以新批次为准。

### 选题与工作量

| 参数 | 内容 | 每型号每轮严格首答 |
|---|---|---:|
| `--suite original` | [原六题](../r22/cases/)及 [R23 题面转换](../r23/grading23.py) | 36 |
| `--suite previous` | [R24 的 24 题](../r24/cases/) | 144 |
| `--suite plus` | [R25 的 24 题](../r25/cases/) | 144 |
| `--suite next` | [R26 的 24 题](../r26/cases/) | 144 |
| `--suite retest` | 上述原 78 题，主试验默认 | 468 |
| `--suite full` | R27 新增 24 题 | 144 |
| `--suite engineering` | R27 的 12 道工程任务 | 72 |
| `--suite all` | 原 78 + 新 24 + 工程 12，分层评分 | 684 |
| `--study impact` | 18 题，四组，两种加载 | 144 |
| `--study probe` | 72 个情境，规定与自主各一次 | 144 |

一次严格主试验、贡献专项和一种完整预检合计 972 卷。开启开发返工时最多 1,800 次作答尝试，另计工具续答。额外收窄菜单预检另加 144 卷。快速全库主试验 local 458 卷、tool 488 卷，贡献专项两者均为 144 卷。用 `--tasks` 替换 `--suite` 可指定子集。

[贡献专项](materials27.py)沿用 R26 的 12 题，再加 hard-review1、hard-money1、hard-async1、eng1、eng5、eng9。C 强制保留三个入口，D 去掉交付，R 去掉审查，T 去掉团队。连同所属预载页、工具候选和返工页一起移除。按需时保留其余短入口，避免自动路由抵消移除实验。该 C 与主批 C 分开统计。

### 工具读页

先运行三题预检。分别查看每个型号的 P 组和宿主异常，再决定是否发完整预检。以下各批独立执行，不自动补跑。

```sh
HOST=ollama
python3 -B r27.py run --host "$HOST" --all --study probe --tasks read1 read2 read9 --out "$HOME/r27-$HOST-smoke"
python3 -B r27.py run --host "$HOST" --all --study probe --out "$HOME/r27-$HOST-open"
python3 -B r27.py run --host "$HOST" --all --study probe --guarded --out "$HOME/r27-$HOST-guarded"
```

保留 48 个旧情境，增加 24 个，总计 36 个不读、21 个单页、15 个双页。P 指定读取集合或禁止读页，N 只收到请求与菜单。两组均要求实读记录、页末本批校验码和交卷格式正确。开放模式提供相同七页菜单，用于观察模型自主选择。收窄模式先按请求筛到最多两页，当前 36 个负例均无工具，测量规则和模型的联合结果。预检不返工、单列计量，不纳入开发得分。离线 `routes` 只核对规则，无法验证宿主支持。

```sh
python3 -B r27.py run --host ollama --models m01 --suite all --both --reader tool --max-output 4096 --retry --out ~/r27-tool-main
```

把 m01 换成已确认的本地标识。开发批次默认 `local` 仅预载，`tool` 在按需卷上对尚未加载的候选页开放一次同会话 `read_guides`，最多两页。无候选时不挂工具。B 有 32 道可补读，其中 plus-async2 和 plus-money3 各有一项必读页待补。C 有 30 道可补读，114 题的目标页已由规则全部预载，所以此处主要观察多读。工具实读、跳过、宿主未核实、未提供和缺卷分别记录。返工单独发起，保留实读内容，不重复开放工具。

### 其他模型与宿主

`--all` 使用宿主返回的全部标识，别名可能指向相同权重并产生重复费用。可改用 `--models`。Codex 可指定统一的 `--effort`，保留原生事件核验。Ollama 只使用已安装权重，逐段校验，默认输出预算 2,048，工具续答共用该预算。无原生适配时使用可信命令或手工队列。

```sh
python3 -B r27.py run --host command --program /path/to/adapter --models m01 m02 --suite all --both --retry --out ~/r27-command
python3 -B r27.py prepare --models m01 m02 --suite all --both --out ~/r27-manual
python3 -B r27.py score ~/r27-manual
```

适配器接收一个型号参数，从标准输入读试卷，标准输出只写原答。手工时按 queue.csv 逐卷开启空白会话，仅提交 papers 中对应正文，将回复原样写入 answers 的对应路径后评分。手工不返工。命令与手工均无原生工具或 Token 计量。

## 新题与工程验收

| 题号 | 依次打开题面 | 判据 |
|---|---|---|
| hard-review1–6 | [候选名单的筛选与截取](cases/review1.md) · [目录索引的覆盖与写入次数](cases/review2.md) · [切片分段与空区间的计数](cases/review3.md) · [优惠券适用范围与实扣记录](cases/review4.md) · [传感器读数的顺序与通知](cases/review5.md) · [批处理去重与预览结果](cases/review6.md) | 8 个样本，逐项和组合比较基线、历史、回归及最小见证 |
| hard-money1–6 | [金额返还的门槛与撤单](cases/money1.md) · [金额兑换的手续费与试算](cases/money2.md) · [金额按序均摊与撤销](cases/money3.md) · [金额换算中的负余数](cases/money4.md) · [金额结算中的整箱运费](cases/money5.md) · [金额归集中的抵扣顺序](cases/money6.md) | 金额、反转、舍入、上下限与多步写回 |
| hard-async1–6 | [异步增量与整包覆盖](cases/async1.md) · [异步定时器的归属与同刻调度](cases/async2.md) · [异步副本的首次多数通知](cases/async3.md) · [异步租约释放与代次推进](cases/async4.md) · [异步重试的唤醒与递增间隔](cases/async5.md) · [异步区间复制的强制替换](cases/async6.md) | 版本、租约、重复通知、顺序与持久状态 |
| hard-proof1–6 | [班次表与首发时间](cases/proof1.md) · [库位编号与空备注](cases/proof2.md) · [价格标签与币种](cases/proof3.md) · [站名换行与站台尾空格](cases/proof4.md) · [坐标与时区标记](cases/proof5.md) · [索引模式与组合字符](cases/proof6.md) | 回执顺序、冲突、实物与放行，3 应放、3 应拦 |
| eng1–4 | [预约日历的时区换算](cases/eng1.md) · [双倍采样坐标的图例索引](cases/eng2.md) · [扫描网格的镜像与选区](cases/eng3.md) · [可空采样值的反向刻度](cases/eng4.md) | WSGI 内存请求、JSON 传输、文件落盘与独立端验收 |
| eng5–8 | [归档本地时间的整点索引](cases/eng5.md) · [流水区间的右闭编号](cases/eng6.md) · [轨道偏差的交错存储](cases/eng7.md) · [容量快照的百分数展示](cases/eng8.md) | SQLite 真事务，四处注入故障、回滚、重开读库 |
| eng9–12 | [双向里程的幅值交换](cases/eng9.md) · [巡检位置的往返坐标](cases/eng10.md) · [偏差率的有符号交换](cases/eng11.md) · [索引分段的代表值](cases/eng12.md) | CSV 实物回读、字节、空批策略与放行判断 |

工程题在隔离工作树中替换指定配置字段，使用真实的 WSGI、SQLite、CSV 与文件读回。模型交受限编辑和轨迹，固定宿主完成实际操作。无需网络、生产权限或运行模型提供的任意程序。该测试不覆盖开放式仓库编程或真实生产发布。新 24 题共 36 项公开、210 项隐藏判据，工程题 24 项公开、100 项隐藏。整卷要求全部判据通过。

## 评分与封存

1. 比较前确认宿主、型号、预算、代码版本和材料摘要。严格主试验按同型号、同题、同轮取完整六格，贡献八格、预检两格。任一宿主错误或缺卷排除该对照块，异常仍列入全量。无效或截断算失败。按型号、题库、加载方式分别看首答和末答。
2. 格式通过仅表示可评分，类型、字段、表达式和长度按题面检查。编辑范围、原行为诊断、修复、证据与回归漏报和误报分别统计各自有判据的卷。自报 ready 用于统计完成误报。先看整卷结果，不能用分项替代。受限表达式可在单独开发时用 [静态检查](../../../development-delivery/skills/development-delivery/scripts/constraint_check.py) 核对字符和 AST 数，盲测不向任一组开放额外工具。
3. 仅启用 `--retry` 后，格式或公开失败可返工一次。反馈含公开失败项，超限时带实测值与上限，隐藏判据不反馈。以末答计最终通过，返工率按已发首答，未开启时留空。旧原答复评保留当时的实际尝试。
4. Token 取宿主输入加输出，含返工和已计量的工具交互。缓存与推理各为子项。完整成本缺数时留空，分段已知值单列。每份正确成本用合计除以通过数。按同材料重复首答的波动解释小幅胜负差异。
5. 开发选页另看实读、遗漏、多读和命中率。移除组按可用目标页评价，另列已移除目标。先看 P 组与异常，再看 N 组。无读页不代表工具可用。

| 产物 | 复核用途 |
|---|---|
| REPORT.md | 分型号用量、配对、四级入口、分项、同材料波动、引用与异常 |
| summary.csv | 每卷首末检查、input_sha256、level、页次、失败、时长与用量 |
| totals.csv | 全量含异常，按题库、型号、组和模式 |
| breakdown.csv | 可比较卷按题类、题目、轮次和顺序细分 |
| comparison.csv | 右减左的首末胜负、返工和用量差，identical_pairs、identical_flips 与分材料用量差 |
| plan.json、manifest.json | 私有分组、程序及材料摘要、签发、封存记录 |

每卷先记录签发，再原子保存回执。中断后仅恢复尚未签发的任务。已签发而回执丢失的卷保留缺失，避免重复付费。恢复需原宿主、相同目录和权重，命令适配器还需同一 `--program`。已封存批次只复算。保存首次输出的 Record root，解压到新目录，用相同程序与材料核对。

```sh
python3 -B r27.py progress ~/r27-ollama-main
python3 -B r27.py resume --host ollama --out ~/r27-ollama-main
python3 -B r27.py score ~/r27-ollama-main
python3 -B r27.py pack ~/r27-ollama-main
python3 -B r27.py score ~/r27-restored --expect-root "$ROOT_HASH"
```

开发批次退出 0 表示已收齐可评分卷，不保证答对。缺卷、异常、无效、截断或 P 组控制未通过返回 1。保留原始失败和全部未配对数据。
