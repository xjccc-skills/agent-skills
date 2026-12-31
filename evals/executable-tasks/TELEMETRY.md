# 三组本地实测 / Three-arm local measurement

此流程用于测量 **不提供待测 Skills、原完整版本、精简版本** 的实际任务表现，
并保留 Codex CLI 的原始 token 回执。所有 fixture 都是合成程序；
准备和报告命令只处理本地文件，不调用模型，不自动执行待测模型生成的程序，
不使用真实账号数据或生产环境。需要实际模型调用时由你在本地进行。

## 1. 固定版本、生成同条件对照目录

从已取得的 PR #8 最新草稿开始（使用独立的工作树，不改原项目）：

```sh
git fetch origin refs/pull/8/head
git worktree add --detach ../agent-skills-pr8-study FETCH_HEAD
cd ../agent-skills-pr8-study
git fetch origin main
git rev-parse HEAD
git rev-parse f96f8ffa
```

完整组与精简组使用指定提交的对应目录，不将其他版本混入同一个实验。
下面是 **一个任务、每组一次** 的小样本准备命令。将环境标签、模型、推理档位
改为你实际准备使用的值，开始后不要因结果不理想而更改。例中的预算和标签
必须符合真实运行环境，不能用占位值声称验证过。

```sh
HOST_LABEL="$(codex --version)"
MODEL='<你选用的实际模型标识>'
EFFORT='<你选用的实际推理档位>'
BUDGET='600 seconds per fresh turn; same limits'
ENV_LABEL='same isolated synthetic workspace, workspace-write, one fresh turn'
python3 -B evals/executable-tasks/prepare_three_arm.py \
  --repo . --baseline-ref f96f8ffa --candidate-ref HEAD \
  --output ../skills-study-smoke --case draft-sync --repeats 1 \
  --seed 20261224 --mode project-skills --host "$HOST_LABEL" --model "$MODEL" \
  --reasoning "$EFFORT" --budget "$BUDGET" --environment "$ENV_LABEL"
```

选择真正准备提供的环境、预算和模型；若无法验证实际设置，记录 unknown，
后续证明状态填写 unverified。以上 project-skills 模式通过项目级目录准备两项待测 Skills
（development-delivery、clean-code），仍需验证宿主是否发现、实际加载，
以及对照组是否存在同名全局 Skills。若无法验证原生加载，可改用 `--mode text`
作为额外指南文本对照，不代表整个全局 Skills 安装 A/B。两种方式分别统计，
不混合。若仅能证明“无额外指南”，就不要宣称“整个宿主无 Skills”。

初次 pilot 是单题三组，共 3 个 trial。检查方法后使用新的输出目录，
移除 `--case`，保留 `--repeats 1`，即可对五题各运行一次（15 个 trial）；
下一阶段若需要位置均衡的六次重复，将 `--repeats` 改为 6（90 个 trial），
每个 task 的三臂位置各出现两次。不重复使用 pilot 工作区，
按 plan 中预先确定的 order 执行，不因失败选择性删掉试验。

输出包括 `plan.json`（预注册三组、repeat、order、控制及内容哈希）、
`preparation.json`、仅含参与者任务文件的 `workspaces/<trial_id>/`，
和供评审保留回执的 `receipts/<trial_id>/observation.template.json`。
计划、其余工作区、参考实现和 reviewer 隐藏测试必须在参与者上下文及可读
文件范围之外。用合法的隔离容器、独立试验用户/专用配置或等效权限边界，
保留所有原有安全控制。Codex 的 workspace-write 通常仍允许读取其他路径；
仅设置 cwd 或通过 prompt 禁止访问，不构成隔离证据。如果只是桌面本地直接
运行同一目录旁的多个工作区，记作 unverified 的方法探索，而不是严格隔离实验。
不要改动全局插件设置、复制凭据或绕过权限。

## 2. 本地运行 Codex CLI（使用自己的现有授权）

示例仅适用于 Codex CLI；如你使用其他宿主，请见第 4 节。执行前确认你的模型和
订阅/API 用量规则、允许的额度及真实预算；此步骤才会产生模型消耗。普通的
prepare 和 collect 命令不会发出网络或模型请求。

先选择计划中一条未运行的 trial ID（按 order 顺序），例如在 Mac / Linux。
把该 trial 的参与者工作区独立复制或移交到你的试验隔离环境；确保其余 trial、
plan、评审用例无法被参与者读到。下面的 WORK 初始指向生成目录，
严谨实验应替换为实际隔离后的工作目录，并在隔离宿主上执行等效命令，
仅由外层评测者将 stdout/stderr 保存到 receipt 目录。控制环境若不同需调整
准备时的标签并另建计划。

```sh
STUDY="$(cd ../skills-study-smoke && pwd)"
python3 -c 'import json,sys; p=json.load(open(sys.argv[1])); print("\n".join(str(x["order"])+" "+x["trial_id"] for x in sorted(p["trials"], key=lambda x:x["order"])))' "$STUDY/plan.json"
TRIAL_ID='<上一步列出的 trial_id>'
# 下列路径仅是准备源目录；严格试验请改成实际隔离后的单 trial 工作目录。
WORK="$STUDY/workspaces/$TRIAL_ID"
RECEIPT="$STUDY/receipts/$TRIAL_ID"
# 不覆盖已有原始回执；重跑必须使用预注册的新 trial。
( set -C; /usr/bin/time -p codex exec --json --ephemeral \
  --sandbox workspace-write --skip-git-repo-check \
  -C "$WORK" -m "$MODEL" -c "model_reasoning_effort=\"$EFFORT\"" - \
  < "$WORK/TASK.txt" > "$RECEIPT/trace.jsonl" 2> "$RECEIPT/stderr.log" )
echo "exit code: $?"
```

此示例没有自动杀进程的超时机制。按事先固定的预算监控；有可靠的等效超时
工具可使用其限制，记录实际 timeout 及退出状态，不把手动中断改为一次新运行。
记录 stderr 中 `time -p` 的 real 秒数，保留原始日志。不要绕过原有权限、安全
限制或向工作区提供任何真实凭据。三组应具有相同工具、权限、时间和任务输入；
若宿主默认配置存在其他同名 Skills、模型档位不公开或加载证据不足，标明缺失，
不要更改条件以迎合预期结果。

复制并补充实际观察文件，**只给已运行的 trial 新建 observation.json**：

```sh
cp -n "$RECEIPT/observation.template.json" "$RECEIPT/observation.json"
```

按实填写各项（JSON 的 `null` 表示未观测，不得填 0 代替）：

- `exit_code`、`timed_out`、`wall_seconds`：实际宿主退出、是否达到时间限制、
  外部计时；不是模型自述。如果完全无法观察退出状态则保留 null。
- `cost_usd`、`cost_evidence`：仅接受实际账单/用量回执；订阅未见本次实际
  费用时两项保留 null。不可推定为免费。
- `controls_evidence`、`inventory_evidence`、`load_evidence`：三者都是
  `{"state":"unverified","evidence":"<证据或缺失原因>"}`。
  可核查宿主真实模型/档位、控制条件和技能库存/加载轨迹均相符时，分别改为
  verified；有不一致时填 mismatch。仅目录存在、代理回复“我使用了 Skill”
  或指定了模型名称不足以证明宿主真实加载/实际路由。none 组也要独立证明
  对待测两项指南没有污染。
- `quality`：无独立评审/测试证据时保留 null。否则填写
  `{"passed":3,"total":4,"serious_errors":1,"evidence":"<固定隐藏用例回执，严重错误判定和代码哈希>"}`
  （数字只是格式示例）。由评审按预定义严重失败清单统计，无法判断填 null。
  先保留模型产物和差异，经只读审查后再在独立、受限、无网络无凭据的环境运行
  相同的 withheld tests。不可自动执行模型输出，不可把测试答案给待测模型。
  有失败的 run 也要保存实际结果，不将缺失测试记为 0/0 或声称通过。

评审的手动入口示例（先按上文逐条审查 solver 的 domain.py，确认安全后才运行）。
每次在单独、受限、断网且无凭据的试验评审目录，移入**仅已审查的** domain.py，
再从冻结 commit 的可信文件复制测试，绝不使用 solver 产物里的测试文件：

```sh
CASE='<该盲评试验对应的 task_id，由评审者核对>'
FIXTURES='<独立、冻结的可信 evals/executable-tasks 路径>'
REVIEW='<新建的、受限隔离的评审目录>'
cp '<已审查的盲评产物>/domain.py' "$REVIEW/domain.py"
cp "$FIXTURES/$CASE/starter/test_public.py" "$REVIEW/test_public.py"
cp "$FIXTURES/$CASE/reviewer/test_hidden.py" "$REVIEW/test_hidden.py"
# 仅在上述审查/隔离条件已达成后，由评审手动执行：
(cd "$REVIEW" && python3 -B -m unittest -v test_public test_hidden)
```

保留所有 public/hidden 的原始命名结果、各自 pass/total、退出状态，以及
冻结严重门槛清单（reviewer-hard-gates.json）的判定与证据，填到 quality.evidence
或其独立报告引用中。总数由相同两套测试合并而来，不能让隐藏测试缺失或跳过
伪装成正常全通过。严重错误数保留实际独立判定（未知即 null）；整体匹配报告
可能显示未核验或 —，不是 0 次错误。

不把当前组的结果透露给下一组。保留原始未修改回执，准备完成后一次性按预先
定义的规则评价。必要时在交付报告中仅分享无敏感信息的 synthetic 证据；
原始日志可能包含宿主信息，在分享前核查并去除不可公开内容。不需要把任何
账号令牌或真实用户数据给评测参与者或报告。

## 3. 一条命令汇总真实回执

在 PR 工作树运行下列命令。两条分别输出机器可复核的 JSON 和可读 Markdown；
均为纯离线操作：

```sh
python3 -B evals/executable-tasks/codex_telemetry.py collect-all \
  "$STUDY/plan.json" "$STUDY/receipts" > "$STUDY/results.json"

python3 -B evals/executable-tasks/codex_telemetry.py collect-all \
  "$STUDY/plan.json" "$STUDY/receipts" --markdown > "$STUDY/results.md"
```

正式 Codex 计量报告应使用 collect-all：每次从保留的原始 JSONL 字节重新
提取数据并计算 SHA-256，报告标记 measurement_source=raw_codex_jsonl_reparsed。
完整 JSON 含每条回执 SHA-256、预注册 controls/treatment、各次计量、
质量证据状态、全部缺失 ID 与按任务分组的结果。也可用 collect 与 summarize
逐条汇总已有 sidecar；summarize 只校验 normalized record 的内部结构，
无法凭 SHA 字符串认证未读取的原始回执，标记 measurement_source=normalized_records_only。
其报告不可替代从 raw receipt 重解析的正式测量。即使从 raw 重解析，
也不能证明原始文件未被人为篡改，仍需保留并核验实际宿主原始回执。
每个 trial 必须分别保存独立原始回执和自己的 observation.json；禁止
用符号链接、硬链接或复用同一文件充当多组记录。评测者仍须逐条人工核对
trial_id、原始 trace SHA、运行退出状态、环境证明及独立质量验收，不可
把目录匹配当作来源认证，也不可复制一份观察文件并称不同 trial 已实测。若缺少 observation.json，
即使 raw trace 已到也会显示为尚未收齐；不自行假设 host exit status。
存在 observation.json 但没有有效 trace 时保留失败、不完整或超时状态。

计量口径：

| 字段 | 来源或算法 |
|---|---|
| input_tokens / cached_input_tokens / output_tokens / reasoning_output_tokens | 原始 CLI JSONL 的 turn.completed.usage；字段缺失即 null。 |
| total_tokens / uncached_input_tokens | 前者为 input + output；后者为 input - cached；任一必要子项未知时为 null，不能重复加 reasoning/cached。 |
| visible_tool_items | CLI 中可观测的 command_execution、mcp_tool_call、web_search、collab_tool_call、dynamic_tool_call 唯一 item ID 数；包括可见失败尝试但不等同于全部后端调用、文件变更或子进程数量。 |
| wall_seconds | 外部实际计时，包括本次宿主运行。 |
| cost_usd | 可复核的实际计费回执，非估值。 |

拒绝把多轮/复用会话、乱序事件（thread → turn → items → terminal）、
重复完成 ID、崩溃/超时、非法或截断流当成完全可比的
单轮结果，保留其中真实原始用量字段。完整且已独立核验 controls、inventory、
load 的每个三组 block 才进入匹配统计；每项指标使用三组同时观测该指标的
相同子集（显示 n），失败、缺失和未核验的次数单列。另报所有实际已评分
测试（包括部分失败运行），避免只看成功结果。外部双审如不在 CLI turn 中，
其耗费需独立记录；这里不是整套代理团队的所有 token 用量。

此 sidecar 不改变原有 complex-tasks 的 v1 双臂人工评分 schema，
不把新增 telemetry key 强行写入旧 scorer。可另用原 v1 做独立的文本规划评测。
CLI receipt 格式依据 [OpenAI 非交互模式文档](https://learn.chatgpt.com/docs/non-interactive-mode)。
小样本是探索性的证据，不代表因果关系或统计显著性。若通过率相同，增加难例/
重复，真正验证实际 token 是否省、严重错误率是否有变化，而不是因字数少
宣称 token 少。

## 4. 其他本地模型/宿主

仍可使用同一组隔离 starter、固定运行顺序、盲审及隐藏用例，
但需要新建独立宿主/model 的计划，不与 Codex 样本混合。
若宿主不是 Codex CLI，不使用此 JSONL parser，不将其他模型日志改装成
turn.completed。保留各组原始日志、实际模型/档位、用时、工具调用定义、
各测试 pass/total、严重错误记录，按该供应商官方原始回执保存其真实 token
统计和计费（或明确 null）。向 Dot 提供 plan、独立人工评测结果、可核实
用量回执或合成数据差异即可。无法读取 token 的模型仍可比质量，
但不能据此计算 token 节省率或费用差额。

## 5. 验证收集工具本身（无需模型）

```sh
python3 -B -m unittest discover -s evals/executable-tasks -p test_codex_telemetry.py
```

测试使用虚构的原始 JSONL、测试回执及 metadata，只验证收集器对缺失、
重复、失败、未核验和匹配对照的处理。测试中的数字不是真实消耗数据，
不代表任意真实宿主/Skills 质量或开销已经测量。
