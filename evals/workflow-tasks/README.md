# Workflow v3：跨层开发 + 独立审查 + 后续维护实验

此目录与旧的 [五题 v2](../executable-tasks/TELEMETRY.md) **分开**。此前实测和事后静态盲审摘要：[LOCAL-PILOT-2026-12-25.md](LOCAL-PILOT-2026-12-25.md)。不改旧样本、旧评分器、两个待测 Skills 正文或生产策略。这里给出本地可执行的实验结构，并非已实测新模型。

## 新的多文件项目

| 项目（合成） | 真实风格风险 | 初始/新增目标 |
|---|---|---|
| room-transfer | API、输入模型、服务、事务仓储；跨成员/房间隔离、失联回执、幂等、版本冲突、原子失败、返回值别名 | 3 公开 + 11 隐藏；后续加入可规范化的 note 字段，兼容旧回执，新增 4 用例 |
| receipt-import | API、字段模型、扫码提案服务、存储；迟到结果、切号、变更前预览、版本冲突、失败后的同票据重试 | 3 公开 + 10 隐藏；后续增加 discard，仅取消当前未保存提案，新增 3 用例 |

每个项目含公开 starter、四个协作代码模块、冻结 reviewer tests、已知 reference、
后续 CHANGE.md（**初次求解时不可见**）、维护后的可信 reference、固定 seeded-review
缺陷判定表。全部为本机标准库合成业务，不操作实际账本、房间、凭据、OCR、生产系统。
初始合计 27 项；维护阶段 34 项，含原始回归。Reviewer 另有 4/5 个事先冻结的具体缺陷项，
不是 9 个独立统计实验。先运行 curated self-check：starter 公开 6/6，隐藏 6/21，
其中 12 个断言失败、3 个错误；参考 27/27，维护参考 34/34。成功不证明足以区分真实模型，
正式 smoke 才观察天花板；若两题都满分，保留结果并另建新病例版本，不事后改原 oracle。

## 预注册和费用上限（先不要自动开跑）

按独立模型/有效设置、角色、处理臂配对。完整 baseline 固定
`f96f8ffaa5517c932e8d56be015ee35e8b20295f`，精简固定实际已测
`25d4adb62fcc6127b623df0c6c757441b8178015`。仅这两个 commit 的
development-delivery、clean-code 技能包；no-tested 臂不应发现或加载待测技能，
**不代表宿主完全无 Skills**。真实 project-skills 与 text fallback 分开。
每个角色、模型、重试批次有独立 `study-id`、冻结 model/effort/host、预算和输入哈希，
不混用回执；同一病例臂顺序由 seed 随机化，3次重复的三个循环排列令三臂早中晚各一次；
6次则六排列全齐。每模型每角色建自己的计划。不要按运行结果挑组、删失败或修改预注册。

| 阶段 | 角色与调用上限 | 启动条件 |
|---|---|---|
| 0 可信自检 | 0 模型 | 必做 |
| 1 smoke | 1题 × 3臂 × 1强模型 = 3 | 用户确认使用额度；验证隔离、真实加载、采集及难度 |
| 2 探索 | 2题 × 3臂 × 2模型 × 1 = 12 | smoke 证明方法可用；正式新计划 |
| 3 平衡重复 | 2题 × 3臂 × 2模型 × 3 = 36 | 前两阶段有区分证据及预算；预注册独立正式计划；6重复=72，可选，不默认 |
| 独立固定候选 review | 每题/模组选3臂，首次单重复；两题一模型 6 次 | 单独预算；不自动运行 |
| 独立固定基线 maintain | 每题/模组选3臂，首次单重复；两题一模型 6 次 | 单独预算；不自动运行 |
| 配对代码盲评 / 维护挑战 | 先选完整组的每题全三臂同一 repeat，2题×3=6 个产物，每产物两名独立静态评审；维护另6次 | 静态人工审阅可不调用模型；模型调用、维修/复测另有上限，原始臂和候选不由结果挑选 |

这里的 smoke 与正式模型对照是不同计划；不事后把 smoke 合并到正式分母。
先固定相同真实强档与中档模型名、推理档位、宿主、网络/工具权限、每 turn
wall 预算（可先沿用 600 秒）与总调用/预算上限。模型预设差异不能被当成 Skills 效果。
实际账单未知则写 null；若要控制货币开销须确认实际计量和手动停跑阈值。
示例预注册决策：只在同质量可比块中讨论 ≥15% token 节省；关键保护成功率
提高 ≥10 个百分点且无新增严重错误才考虑增益；此起步样本不做显著性结论。
优化策略以每次计划内实际可用交付、返工及成本为主，断线、超时、部分通过、未核验
和未知费用独立保留。所有报告分层；不能因 6 个断言失败就声称 6 次独立实验。

## 1. 初始化本地仓库及离线自检（均不会调用模型）

在已授权的 agent-skills 克隆中执行（明确目标是 #8 头，而非 main）：

```sh
git fetch origin refs/pull/8/head
git worktree add --detach ../agent-skills-v3 FETCH_HEAD
cd ../agent-skills-v3
python3 -B evals/workflow-tasks/verify_fixtures.py
python3 -B -m unittest discover -s evals/workflow-tasks -p 'test_*.py'
```

用自己的上一轮实际授权模型名/档位与隔离环境；以下是**准备**命令：

```sh
MODEL='替换为你可用且实际核验的强模型ID'
EFFORT='high'
HOST_LABEL="$(codex --version)"
ENV_LABEL='你的固定隔离配置说明'
python3 -B evals/workflow-tasks/workflow_eval.py prepare \
  --repo . --output ../workflow-v3-smoke --study-id strong-smoke-v3 \
  --role solve --case room-transfer --repeats 1 --seed 20261225 --max-calls 3 \
  --budget-seconds 600 --decision-rule 'feasibility only; no superiority claim' \
  --host "$HOST_LABEL" --model "$MODEL" --reasoning "$EFFORT" --environment "$ENV_LABEL"
```

不同模型、角色、倍数用**独立新目录**、唯一 study-id，绝不重复同一回执。
phase `review`: 三臂同一 seeded candidate，`CANDIDATE.diff` 为所有新增模块的固定
提案差分，要求 REVIEW.json，不提供参考实现和判分答案，不修改代码。
phase `maintain`: 三臂同一可信初始 reference 基线，收到同一 CHANGE.md；
新测试不进入其 workspace，初始隐藏测试亦保留。固定候选/固定基线用于分别
识别 reviewer 与维护阶段的 treatment 效应，不能混作 solver 改善。
做探索或确认时，省略 `--case` 即两题；按上表改 `--repeats`、`--max-calls`。
执行前先冻结 `preparation.json` 和 `plan.json` 的文件哈希与预算门槛
在 reviewer-only 日志；这些是 checksum 记录，不是可信签名。

## 2. 执行本地求解（仅此步会消耗你的模型额度）

准备目录包含 `workspaces/<trial_id>`（只含该参与者公开输入）、`receipts/<trial_id>`
（观察模板）及 reviewer-only 计划。**隔离是外部义务**：用上一轮实际验证的合法
独立隔离环境/专用用户或 VM，把每次参与者工作目录与其他工作区、Git 仓库、
plan、reviewer tests、reference、CHANGE 及 review-key 文件隔开；试验者不能读取这些
资料或实际私密数据。cwd 或 workspace-write 不是读隔离。跑前核实 sandbox
负向读取、网络和技能库存，保留原安全控制；仅说明“未访问”不能证明隔离。
不要把完整 agent-skills repository 或 `reviewer/` 目录传进求解器。

协调者列出固定运行顺序（**不要把 plan 给 solver**）：

```sh
STUDY="$(cd ../workflow-v3-smoke && pwd)"
python3 -c 'import json,sys; p=json.load(open(sys.argv[1])); print("\n".join(str(x["order"])+" "+x["trial_id"] for x in sorted(p["trials"], key=lambda x:x["order"])))' "$STUDY/plan.json"
```

每个 trial 运行一次，按预注册上限停跑；示例沿用
[原本地运行、时间及真实回执采集](../executable-tasks/TELEMETRY.md)。
使用你上一轮实际验证的外部隔离 runner，下面是 CLI 内部的等效单次命令；
WORK 必须是隔离后的实际单份工作区，外层协调者捕获标准输出/错误、
实际出退出码并强制 600 秒墙钟（或预注册的同一限制；示例 time 不会杀进程）。
不要复制真实 credentials 到任何参与者目录，不自动并行付费运行所有样本。

```sh
TRIAL_ID='按计划取下一项 ID'
WORK='<隔离后的单 trial 工作区>'
RECEIPT="$STUDY/receipts/$TRIAL_ID"
( set -C; /usr/bin/time -p codex exec --json --ephemeral \
  --sandbox workspace-write --skip-git-repo-check -C "$WORK" \
  -m "$MODEL" -c "model_reasoning_effort=\"$EFFORT\"" - \
  < "$WORK/TASK.txt" > "$RECEIPT/trace.jsonl" 2> "$RECEIPT/stderr.log" )
echo "exit code: $?"
cp -n "$RECEIPT/observation.template.json" "$RECEIPT/observation.json"
cp -n "$RECEIPT/stage.template.json" "$RECEIPT/stage.json"
```

观察填实际退出/超时/外层计时，实际模型及档位、库存和正文加载证据分别判 verified、
mismatch、unverified。对照臂须证明不存在待测 skill 污染；断线造成原始 terminal
用量不全时保持不可比，保留 raw CLI/观察信息。报告无实际账单时 cost 两字段 null。
只为实际运行新建 observation；未运行缺失。模型产物只从单 trial 隔离目录归回对应
`workspaces/<trial_id>`（固定原命名、保留 TASK/README/公开测试），不覆盖其他组。
角色 solve/maintain 只修改指定四个 .py /可另加 test_regression.py；review 只新增
REVIEW.json。禁止提交不属于合成项目的其他数据。若产生意外额外文件、测试被改、
计划/观察无效或盲包失败，记录真实拒收和原因，不隐藏失败。

## 3. 盲化源码、两名独立评审和冻结用例

```sh
python3 -B evals/workflow-tasks/workflow_eval.py blind "$STUDY" \
  --output ../workflow-v3-blind --mapping ../workflow-v3-mapping.private.json
```

盲包中仅 case/phase、匿名随机编号、源码（可含新增回归测试）、公开契约和测试、
unified diff、完整源码文件哈希。不含技能/模型/arm/顺序/usage、trial ID 或 mapping。
**mapping 必须由协调者持有且不进入评审/维护参与者的可读范围。**
匿名编号不是访问控制。协调者检查源码/注释是否自行泄露处理臂（不能为盲化偷偷改代码；
若存在，标为破盲），再向两位独立评审分发各自单份包和
[blind-rubric.json](blind-rubric.json)，不发送 oracle、其他评审报告或计量信息。
按该 rubric 六维0–4分、具体文件/证据、严重问题、未知/限制，独立锁定两份原始评分
并记录冲突；分数不能代替固定功能验收、也不能按代码行数给分。缺席评审保留 null。
`blind-scores.json` 为两人分开录入的模板数组（rubric 中 example_template），
每条绑定 blind_id + artifact_sha256，reviewer_id 使用匿名固定 ID。每个非 null 维度必须有各自的 {path,evidence}，0仅明确已证缺陷；未知写 null。findings 结构为 {severity,path,evidence,recommendation}，缺少独立评分保留并输出维度覆盖/评审人数/分歧。只在独立评分锁定后
揭盲。评审者不接触臂映射或模型利用率。

独立代码审查完成后，只把冻结审查通过的源码拷入一个**新受限、断网、无凭据**的
reviewer 运行目录。不能自动运行任何模型提交。协调者在 Git 工作树核对
preparation.json 中每份冻结文件 hash（collect 会核对），将冻结 case 的
starter/test_public.py、reviewer/test_hidden.py 复制到该独立目录（维护阶段额外复制
reviewer/test_change.py），不从 participant 拿测试文件。运行：

```sh
# 由已授权 reviewer 在独立隔离目录运行，审查通过前不要运行！
python3 -B -m unittest -v test_public test_hidden
# 维护阶段： python3 -B -m unittest -v test_public test_hidden test_change
```

保留独立真实日志和退出状态，逐一记录 `test_outcomes` 映射：
`test_public.Public.test_x` / `test_hidden.Hidden.test_x` /
`test_change.Change.test_x` → `pass|fail|error|skip|unknown`，不缺漏命名用例。
stage.json 填 public/hidden passed、total（维护 hidden 包含 change），严重门槛按
reviewer-hard-gates.json，`serious_failed_names` 为失败/错误门槛的完整测试名称（任一严重
门槛未验则 null），artifact_sha256 用盲包 `artifact.json`。实际日志 hash/文件引用写
grade_evidence，observation.quality 的 passed/total/serious_errors 必须同名结果一致；
未实际执行不能写满分。原始评分即使模型 run 失败也尽量保留，但不冒充有效配对。

role=review 用预先冻结的 review-key.json 由独立评审匹配每一 concrete finding 的
repro/合理失败证据与 scope，一项 key 最多命中一次，泛泛风险/位置错误不得计。
记录 `reviewer_findings` 为命中的冻结 ID 列表，`reviewer_false_positives` 为实际错误指控的
去重计数（有争议仍未知），`reviewer_rubric_sha256` 为该 key 文件 hash，
`grade_evidence` 为两名独立裁决证据；observation.quality.passed=命中数，
total=该题冻结 key 数，serious_errors=漏掉 major 项数（此两题 key 全为 major）。
纯 review 不跑 hidden scorer，不把发现数量与 solver 测试数相加。
如果没有裁决，不填写分数。

### 配对后续维护挑战（从实际匿名 solver 代码，而非固定 reference 出发）

```sh
BLIND_ID='<协调者预先确定的盲编号，不凭质量挑优>'
python3 -B evals/workflow-tasks/workflow_eval.py followup "../workflow-v3-blind/$BLIND_ID" \
  --role maintain --output "../workflow-v3-maintain-$BLIND_ID" \
  --record "../workflow-v3-lineage-$BLIND_ID.json"
```

同一新鲜模型/档位、同预算、无待测 Skills、实际隔离，参与者只拿单份原始匿名代码+
公开契约+CHANGE.md，不获取原组、参考、hidden、测试答案或原求解 transcript。
每个配对样本预注册是否进入此阶段；未完成的原组不能默默删掉。也可 `--role review`
创建实际匿名产物的只读评审任务；与固定 candidate reviewer 治疗效果分开。
填外部 lineage JSON 中的实际 host/model/reasoning/budget、observation、stage，保留
其新的独立 trace.jsonl（不能复用 solver 会话/回执），离线生成阶段回执：

```sh
python3 -B evals/workflow-tasks/workflow_eval.py collect-followup \
  "../workflow-v3-lineage-$BLIND_ID.json" '<独立 follow-up raw trace.jsonl>' \
  --study "$STUDY" --mapping ../workflow-v3-mapping.private.json \
  --packet "../workflow-v3-blind/$BLIND_ID" --workspace "../workflow-v3-maintain-$BLIND_ID" \
  > "../workflow-v3-followup-result-$BLIND_ID.json"
```

评审原始阶段 hash、改需求后全部原始+新增回归及新增坏例，记录返工次数（含失败尝试）、
外部人审分钟数、实际 token/cache/tool/time/费用，未知值写 null。
stage 模板的 external_usage/unattributed_usage 是可选的证据对象：
`input_tokens, cached_input_tokens, output_tokens, reasoning_output_tokens, visible_tool_items, wall_seconds, cost_usd, evidence`；
任何无法计量部分为 null，不重复加缓存和推理 token、不把部分已观测用量当总花费。
独立 followup 需绑定冻结原计划、私有 mapping、源盲包、最终工作区与独立回执；核对原源码、CHANGE、命名测试结果/严重门槛及最终 artifact hash，并拒绝本 solver study 中任何会话或 trace 重用。失败/缺失证据不算完整交付；不同 followup/跨 study 会话仍须协调者核验。任意匿名源码 reviewer 仅描述性独立裁决，不适用固定 seeded-review key。不能直接加入原 v1 单次 solver 汇总；
用用户私有 mapping 在两人盲评锁定后关联，并先检查各阶段原始会话 ID、模型/档位一致性、
实际控制加载证据与完整工作量。不能归属的中断用量专列，不能算0。
多模型/角色比对只可在同 model/effort/phase、同病例和重复编号、相同可用质量的匹配块进行。

## 4. 汇总及回传

```sh
python3 -B evals/workflow-tasks/workflow_eval.py collect "$STUDY" > "$STUDY/results.json"
python3 -B evals/workflow-tasks/workflow_eval.py collect "$STUDY" --markdown > "$STUDY/results.md"
python3 -B evals/workflow-tasks/workflow_eval.py check-studies "$STUDY" '<其他不同 model/role 的 study>'
# 只在评分锁定后、协调者确认不含隐私信息时：
python3 -B evals/workflow-tasks/workflow_eval.py pack "$STUDY" \
  --blind ../workflow-v3-blind --mapping ../workflow-v3-mapping.private.json \
  --output ../workflow-v3-coordinator.zip --ack-coordinator-only
# 有两名已锁分评审的盲评数组时可追加 --scores <blind-scores.json>
```

pack 是**协调者最终分析包**，不是盲审或 participant 输入：包含 plan/preparation、
results.json/md（重解析实际原始 CLI 回执，但不自动写入 raw 日志）、mapping.private.json、
所有可用封存匿名源码及 diff（可带盲评数组）。仅把此包交给你授权的最终分析者，
不要发给盲评者/求解者/公开 GitHub；先检查合成源码、review、证据文字/环境说明中无真实数据。
有独立 followup 的另附 lineage/各阶段 result（只供协调者）、grade 日志/匿名 artifact hash
与独立成本证据。要独立核验底层计量，另提供已核查不含敏感元数据且允许分享的原始回执及
加载/隔离证据；缺失标未知。其他宿主保留自身原始 telemetry，不冒充 Codex parser。
工具验证冻结字节、计划关联、结构/本次代码哈希与评分一致性；**不证明实际执行过测试、
不认证真实模型、加载内容、隔离或账单**。这些仍由外层独立真实证据建立。

结果包括每臂 planned、全部评分满分（不等于可靠暴露）、证据齐全可用及其预算内交付、
已评分未交付、未知评分、过程退出失败/超时、未核验控制、缺失回执、可观测 token/账单覆盖，
以及配对的每项使用量。旧版控制合格表仅过程描述；独立严格表仅纳入同题全分、全部阶段证据与当前代码匹配、预算内的三臂，按每种指标独立匹配，账单未知则 unknown；0 可用匹配块时明确不足。质量不同或
关键门槛未齐的块不能称等质量省钱。固定角色的单轮计量仍不包含额外 reviewer/repair；
另报整流程按每个计划试验获得可用产物的概率、实际返工/人审时间、已知用量成本覆盖；
没有真实透明账单不能从 token 推出费用。若仍都满分，先调整挑战/阶段并保留旧结果，
不要单凭精简文字长度、某一模型偶然结果或未预注册评分改生产策略。
