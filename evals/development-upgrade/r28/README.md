# R28 · 本地三组盲测与单会话按需加载

[上轮六题实测](R27-RESULTS.md) · [审查与四项修复](R27-REVIEW.md) · [R27 冻结清单](baseline/manifest.json) · [新增题面](cases/) · [路由规则](routing28.py)

[R29 一键盲测](../r29/README.md)已增加原版 R28 对照与跨型号汇总。这里的 C 读取当前指南。核验历史卷请使用[原版和实发版复评流程](../r29/history/README.md#如何复评原始答卷)。

先做离线检查，再查看每个型号的工作量。**只有 `run` 和 `resume` 会发题，可能消耗额度。** 程序不下载权重，不按型号改题、选页或调分。未安装的宿主无需启用。

## 从六题开始

在 PR #8 对应分支或已下载的仓库根目录使用 Python 3.12，需标准库 SQLite。输出目录应在仓库外且尚不存在。下面用 Ollama 举例，已安装并能使用 Codex CLI 时可把 HOST 换成 codex。

```sh
cd evals/development-upgrade/r28
python3 -B -m unittest discover -p 'test_*.py'
python3 -B r28.py routes
HOST=ollama
python3 -B r28.py list --host "$HOST"
python3 -B r28.py budget --host "$HOST" --all --suite focus --both --quick --retry
```

核对型号列表与预算后再运行。可把 `--all` 换为 `--models m01 m02`，用目录中实际可用的标识替换示例。一次选中多个别名可能重复计费。每个批次使用一个新目录。

```sh
python3 -B r28.py run --host "$HOST" --all --suite focus --both --quick --retry --out "$HOME/r28-$HOST-focus"
```

这六题沿用上次的 plus-money2、new-review2、plus-review3、next-simple1、hard-async1、eng5。36 格中只有 A 组 6 格引用相同材料，**每型号 30 份实发首答，最多 30 次返工**。R27 当时有 12 格引用，其中 B 为 R26。本次 B 为 R27，足本和短入口不同，两种材料都要发。

若要快速核对新题，可选 `--tasks edge-money4 edge-async1 edge-review3 eng13 eng18 eng21` 替换 `--suite focus`。复核批、严格主批和贡献批各自封存，不叠加成独立样本。

## 严格盲测与独立贡献

以下命令均沿用上方工作目录和 HOST。预算不请求推理。主批与贡献专项独立运行。

```sh
python3 -B r28.py budget --host "$HOST" --all --suite all --both --strict --reader local --retry
python3 -B r28.py budget --host "$HOST" --all --study impact --both --strict --reader local --retry
```

```sh
python3 -B r28.py run --host "$HOST" --all --suite all --both --strict --reader local --retry --out "$HOME/r28-$HOST-main"
python3 -B r28.py run --host "$HOST" --all --study impact --both --strict --reader local --retry --out "$HOME/r28-$HOST-impact"
```

| 测试范围 | 参数 | 每型号单轮独立首答 |
|---|---|---:|
| 原 114 题复测 | `--suite retest --both --strict` | 684 |
| 新增 24 题，含 12 工程 | `--suite full --both --strict` | 144 |
| 全 138 题 | `--suite all --both --strict` | 828 |
| 全 138 题快速复核 | `--suite all --both --quick` | 690 |
| 只测历次 24 道 eng 工程题 | `--suite engineering --both --strict` | 144 |
| 24 题逐个移除三个 Skills | `--study impact --both --strict` | 192 |
| 144 个读页情境，开放菜单 | `--study probe` | 288 |
| 同一批情境，收窄菜单 | `--study probe --guarded` | 288 |

主批、贡献和两种读页预检合计每型号 1,596 份首答。主批与贡献若都启用一次返工，合计上限 2,616 次作答尝试，工具续答另计。单独跑主批时默认固定加载，`--on-demand` 仅按需，`--both` 交替两种模式。默认一轮、串行。主批可加 `--repeats 3` 轮换三个位置，六轮覆盖正反顺序，贡献四轮轮换四个位置。`--jobs 2` 只并行不同型号。

### 对照组与材料

| 主批 | fixed 固定加载 | demand 按需加载 |
|---|---|---|
| A | 公共题面与交卷格式 | 相同题面 |
| B | 冻结 R27 完整入口及预定专题 | R27 原路由、短入口与对应专题 |
| C | 当前完整入口及预定专题 | R28 分句路由、短入口与对应专题 |

每卷新会话，分组计划留在本机。题面隐藏组别、型号、标签和答案，指南内容本身可能提示分组。原 114 题沿用原判据。B 的三份入口和七份专题取自 [62814ed](baseline/manifest.json)。联测逐卷核对 R27 的 A、C 与本版 A、B 的原题首答、补读菜单、返工材料。固定对照可观察指南改写的影响，按需对照还涉及路由变化。

[四级选择](routing28.py)依据可见请求，合并各有效分句，不使用答卷、题号或目标专题。纯文本与显式修复共存时保留修复指导。审查和实施独立判断，授权由原始请求决定。路由在本地完成，不增加推理回合。短入口取 SKILL.md 首个二级标题之前，三份合计 4,470 字节，完整入口 7,284 字节。专题均用全文。

| 级别 | C 组按需题数 | 含义 |
|---|---:|---|
| L0 | 4 | 仅事实核对或机械文本，使用公共题面 |
| L1 | 4 | 局部修改，使用交付短入口 |
| L2 | 94 | 根据工作与风险选入口和专题，纯审查仅加载审查入口 |
| L3 | 36 | 明确请求团队或独立职责可并行，保留三个入口与相关专题 |

| 首答指南 UTF-8 字节 | B 固定 | B 按需 | C 固定 | C 按需 |
|---|---:|---:|---:|---:|
| 原 114 题 | 505,580 | 336,648 | 692,129 | 489,773 |
| 新 24 题 | 143,809 | 89,911 | 194,100 | 143,328 |
| 全 138 题 | 649,389 | 426,559 | 886,229 | 633,101 |

C 按需比自身固定少 28.56%，比 B 按需多 48.42%。新题单独统计时 C 按需材料增加，B 漏掉了 edge-money4、edge-async1、eng18 的部分或全部目标页。以上不含公共题面、工具包装、补读和返工，实际 Token 与通过率需实测。已测情境不能覆盖所有自然语言表达。

### 贡献专项

[材料配置](materials28.py)沿用 R27 的 18 题，另加 edge-review1、edge-money1、edge-async1、eng13、eng17、eng21。四个条件共享题面、评分、预算和加载方式。C 保留三个入口，D 移除交付，R 移除审查，T 移除团队。移除同时覆盖所属专题、补读菜单和返工阶段。其余入口即使按需也保留短版，防止自动选角抵消移除效果。保留的指南可能提及被移除的技能名或共同验收要求。结果只衡量移除对应正文后的边际变化。这套 C 单独计分。

查看 comparison.csv 中的 removed_skill，按同型号、同题、同轮比较 C 相对 D、R、T 的首答、最终、返工和用量变化。结合 breakdown.csv 的题类与任务分层查看交付的诊断和范围、审查的漏报和误报、团队指导下的端点及联合结果。阶段检查见 summary.csv 的 first_checks 与 checks。受控宿主验证工程结果，实际多代理分工和客户端自动发现需另行验证。

## 两种读页预检

先跑小批预检。文本生成能力不保证工具可用。正式工具试验建议将 `--all` 换成 `--models` 加已通过小批预检的实际标识。P 指定应读页或禁止读页，N 只给请求与菜单。两者都要核对真实读页记录和页末校验码，预检不返工。P 失败时先检查宿主日志。主试验默认 `local`，无需工具即可在首答前预载。

```sh
python3 -B r28.py run --host "$HOST" --all --study probe --tasks read1 read2 read9 --out "$HOME/r28-$HOST-smoke"
python3 -B r28.py run --host "$HOST" --all --study probe --out "$HOME/r28-$HOST-open"
python3 -B r28.py run --host "$HOST" --all --study probe --guarded --out "$HOME/r28-$HOST-guarded"
```

[旧 72 个情境](../r27/routing27.py)与[新增 72 个](scenes28.py)共 60 个无需读页、45 个单页、39 个双页。开放预检提供相同七页菜单。收窄预检只给规则筛出的至多两页，负例无工具。分别记录无工具、主动跳过、未核实和实际读取。离线 routes 只测路由。

在支持工具的宿主上可把主批的 `--reader local` 换成 `--reader tool`。按需卷仅对未预载的候选页提供一次同会话 `read_guides`，最多两页，无候选时不挂工具。返工保留已读材料，不重复开放工具。不同 reader 的结果单列，换用新输出目录。

## 模型发现与其他宿主

- Ollama 读取本机已安装、可生成文本的本地权重，核对摘要，不下载模型。上下文 16,384，默认每次尝试共用 2,048 输出预算，工具续答共享上限，可用 `--max-output 4096` 调整。
- Codex 需要支持 `debug models --bundled` 与 `exec --ignore-user-config` 的 CLI。目录发现使用临时空配置，执行使用隔离配置，均指定原生服务。list、budget、run 和 resume 走同一选择逻辑，发卷前校验标识与可选的统一 `--effort`。目录不能证明账号授权、实际可用性或底层权重。自定义服务使用命令适配器。
- 可信命令接收一个型号参数，标准输入为题面，标准输出仅返回原答。适配器负责隔离、预算和禁用其他工具。手工按 queue.csv 逐份开启空白会话，仅发送对应 papers 内容，把原答写入相应 answers 路径。手工没有返工。两者都不提供原生用量或补读，计量留空。

```sh
python3 -B r28.py run --host command --program /path/to/adapter --models m01 m02 --suite focus --both --quick --retry --out "$HOME/r28-command"
python3 -B r28.py prepare --models m01 m02 --suite focus --both --quick --out "$HOME/r28-manual"
python3 -B r28.py score "$HOME/r28-manual"
```

## 题库与评分

原 114 题通过相对路径直接复用，保持整个仓库目录结构。原六题使用 [R22 题面](../r22/cases/)及 [R23 转换](../r23/grading23.py)。另有 [R24](../r24/cases/)、[R25](../r25/cases/)、[R26](../r26/cases/) 各 24 题，[R27](../r27/cases/) 24 道普通题和 12 道工程题。可分别指定 original、previous、plus、next、hard 和 legacy。

| 新题范围 | 验收内容 | 公开 / 隐藏 |
|---|---|---:|
| `--suite edge` | [金额、状态和回归审查](tasks28.py)，各 4 题。核对原行为、约束冲突、组合变更、权限与恢复 | 20 / 88 |
| `--suite projects` | [跨组件工程](engineering28.py)，四题一组。JSONL 接口与 SQLite、SQLite 与 CSV、接口与 CSV 放行 | 24 / 144 |

工程答卷仅能提交题面允许的表达式或排列。固定宿主分别验证各端、中间值、实际联动与文件，覆盖 SQLite 故障回滚、重开和 CSV 字节。不会执行模型生成的任意程序或 SQL。受限表达式可在试验外使用[静态检查器](../../../development-delivery/skills/development-delivery/scripts/constraint_check.py)，各组盲测不开放额外工具。

1. 严格主批按同型号、同题、同轮取完整六格，贡献八格，预检两格。任何缺卷或宿主错误排除对应比较块，全量仍保留。无效和截断计失败。整卷全过才算正确，ready 仅用于完成误报。
2. 快速复核只在同型号、同题、同轮、同组比较两种模式的全文、元数据和工具菜单。完全一致时保留固定卷，引用不发题、不计费、不补入样本。只比较两侧实发且可用的交集，另给固定 A、B 对按需 C 的实发配对。
3. 启用 `--retry` 时格式无效或公开检查失败可重答一次。只给原答片段与公开反馈，超限列出实测值和上限。隐藏失分不触发返工。分别统计首答和末答，返工率按返工回执数除以首答回执数计算。
4. 诊断、修复、范围、证据、漏报、误报按有相应判据的答卷统计。工程修复包括实物检查。每份放行策略分别记一次应拒绝、一次应允许的检查机会，每方向任一用例未过就记该方向失败。选页诊断独立于开发任务得分。
5. 总 Token 为输入加输出，包含已计量工具和返工，缓存与推理子项不重复累加。未发返工实际增量为零，发出但计量未知则相关用量留空。每份正确成本按可比组总用量除以最终通过数。重复轮次、题目和别名可能相关。

## 中断、封存与复核

```sh
python3 -B r28.py progress "$HOME/r28-$HOST-main"
python3 -B r28.py resume --host "$HOST" --out "$HOME/r28-$HOST-main"
```

自动批次的 `unissued` 表示尚未签发，`first_unknown` 表示已签发但缺首答回执，`retry_unknown` 表示满足返工条件但缺返工回执。后两者无法确认请求是否到达宿主。计量分母按回执统计，包含宿主错误。未知阶段与对应总用量留空，`measured_tokens` 单列已知小计。完整且无返工的非空组返工用量记 0。

仅对未封存的中断批次执行 resume。保留原目录与宿主，命令适配器需同一 `--program`。已签发且结果未知的任务不重发。已封存批次只复算。首次打印的 Record root 应独立保存。跨平台复算需保留同一提交和原始文件字节，建议用 `git -c core.autocrlf=false clone` 检出。打包生成同名 ZIP，不覆盖旧包。将 ZIP 解压到全新目录后，设置 ROOT_HASH 为首次记录根再核对。

```sh
python3 -B r28.py score "$HOME/r28-$HOST-main"
python3 -B r28.py pack "$HOME/r28-$HOST-main"
python3 -B r28.py score "$HOME/r28-restored" --expect-root "$ROOT_HASH"
```

| 文件 | 用途 |
|---|---|
| REPORT.md | 全量异常、各组首末结果、配对、分层、四级加载与同材料波动 |
| summary.csv | 逐卷检查、回执状态、读页、时长、首答与返工用量 |
| totals.csv | 全量，含缺卷和宿主错误，按题库和型号分列 |
| breakdown.csv | 可比答卷按型号、题类、单题、轮次及顺序统计 |
| comparison.csv | 配对胜负、首答与返工用量差、相同材料波动和移除的技能 |
| plan.json、manifest.json | 程序与材料摘要、私有分组、引用和封存清单 |

主批汇总行 `suite=overall` 已包含各分层，不要重复相加。命令退出 0 表示收齐可评分结果且规定读页控制通过，不保证开发题都正确。缺卷、异常、无效、截断或规定控制失败返回非零。原答、计划、回执、命令路径及 ZIP 仅保存在本机。
