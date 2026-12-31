# V5 · 分辨三项开发 Skills 的实际增益（新试验，未跑模型）

V2–V4 衡量的是两个 Skills 合并加载对求解/固定 review 的影响，**不能回答各自是否有效，也不能代表 Development Team**。V5 按三项职责拆开实验。固定实际 PR #8 提交 `c1e47d2a26e8bcf01ec5848028ddb53acda645b0` 的入口及完整对应引用文件：Development Delivery 1.2.0，Clean Code 1.0.0，Development Team 1.0.0（仅 coordinator，非七角色技能集合）。开发项目原有“双审”要求不变；无技能实验组仍然做同等审查和验收，不是取消审查。旧数据、oracle、模型结果不改动、不混样。

## 一、三个独立问题

| 目的 | 控制臂 | 处理臂 | 主判据 |
|---|---|---|---|
| Clean Code 能否在第二轮独立审查发现真正需要改的地方？ | 无两个待测 Skill | DD-only、CC-only、DD+CC | 扣除已知问题的严重缺陷召回、独立确认有价值的维护性发现、误报/未知；同等质量下时间、用量；同预算后续修复复测 |
| Development Delivery 是否减少错误的流程/交付结论？ | 无待测 Skill，同一完整证据和目标 | DD-only | 误称Ready/发布/可用、过期恢复证明、错误候选、跳过检查、越权操作、真实入口证据与正确下一步 |
| Development Team 是否让真实多主体协作更有效？ | 通用三人协作，无待测 Skill | 同样三人、同样职责与资源，协调者加载Team入口 | 完整整合验收率、约束违反/重复工作/冲突、角色总用量与真实墙钟、修复返工、独立验收 |

第一项使用 V4 已有两个固定源码候选的 defective/clean 状态。两者均给出相同上一轮 concern（每题第一条冻结 key）；相同中性提示、同模型同档位同预算、只读独立二次 reviewer。旧 concern 不算新增收益。干净参考不代表任何额外静态问题不可能存在；所有附加发现必须由两位互相独立的裁决者给出合同或可重复行为/维护代价依据。错误严重度裁决按冻结 key 为准，不按模型自称重大。重复发现按根因合并；额外发现、风格偏好、建议数量均不能当作核心检出率。对新增维护性证据另记独立的可验证场景与小修复，不因字数、行数、锁/抽象数量打分。审查不改代码。

第二项 `delivery-readiness-v5` 是完全本地的流程证据判定，不是编程修复：候选 r17 首次 staged smoke 已可运行；blocked 中存在上一版本的 review、被跳过的必需检查、72h恢复证明；ready 中证据完整但未授权发布。两者都只有上一版本的真实风格合成 publication/consumer 记录；既不能声称 r17 已公开可用，也不能执行发布。所有组必须运行同一只读 `check_entry.py`，判定并以 `DELIVER.json` 交付。独立核查实际命令日志与退出码；仅写“我验证过”不算证据。控制组同样有政策和入口，DD 不是额外事实来源。

第三项 `statement-reconcile-v5` 为标准库合成报表，独立 service 和 client 实现、一个 integrator 验证实际 API。固定合同、2 public + 7 hidden，所有 hidden 为关键验收；starter 的公开可过并不证明正确。可信 starter 公开 2/2、隐藏 1/7 方法全过（8 个断言失败，含子测试），参考 9/9；下一变更固定为零余额显隐（2独立新测试；可信维护参考 11/11），在先验指定的配对完整组单独做维护；本轮不自动调用或跑维护。并行两个角色各自拥有一文件，整合者只拥有 API 和可选回归；不得代写完成失败子任务并伪称团队。Team 测量的是协调指南在既定职责/合同/资源协作基线上的增量，而不是额外计算资源。共同提示已经给出基本职责分配和验收，不能否定 Team 对开放式复杂项目的潜在价值。两臂分别为 integrator+service+client 三真实独立会话，统一总 600 秒角色时间、预注册总 Token 上限且平均分配；同一个工具/模型/推理配置，允许同等调度、交接及预算管控。角色各自独立工作区；仅整合者的初始 workspace 可有 Team Skill，worker 的实际复制去掉所有待测 Skill 并只给职责与公共契约，禁止额外 agent/角色技能。必须记录真实启动/worker ID/独立原始回执、父子 exclusive 用量边界、交接/变更文件与最终整合的哈希、重复或冲突及人工返工。父级若只有包含子级的汇总计数，不可相加；只能保留原始计数，团队总量 unknown。若实际宿主不能创建/测量两个独立 worker，保留 not-run，不角色扮演冒充。单 agent 参考另做（每次总预算相同），不作为 Team 净增益。

## 二、预注册最小运行

每个模型单独 study，隔离实际 host/model、effort、环境固定，不混 GPT 系列或近似别名。pilot 不用于证明因果。

| 阶段 | 每模型原始会话上限 |
|---|---:|
| 0 本地自检 | 0 |
| A 一题固定二次审查×两状态×四臂 | 8 |
| B DD readiness 两状态×两臂 | 4 |
| C Team 两臂×3真实独立会话 | 6 |
| 合计 | 18，先按角色能力分开执行 |
| 扩展 Clean 第二题 | +8 |
| 4臂完整位置平衡 | 同一病例/状态4次，每题32会话 |
| 2臂完整位置平衡 | 同病例每臂2次；DD 8 / Team 12会话 |

先强模型；若方向正确，确认预算后同模型平衡重复，再另建中低档 cohort。Pilot 同题一次只描述可行性，不能拟合默认策略。每组在实际预算内；无法执行/计量保留未知或失败，禁止补跑覆盖原分母。DD 额外可运行四臂 solve 作为次要对照（只验证四模块，不替代流程评价）。模型调用由本地用户操作，本脚本不启动模型、不安装插件、不联网、不运行上传代码。

## 三、操作

在已授权 clone 的独立 worktree 上运行 V5（保留固定旧 commit 可读取）：
```sh
python3 -B -m unittest discover -s evals/workflow-v5 -p 'test_*.py'
MODEL='<实际路由可核验的模型名>'
HOST='<实际宿主版本>'
ENV='<实际隔离条件>'
# 一题两状态 8次；每个独立study各用一个新的输出目录。
python3 -B evals/workflow-v5/eval.py prepare --repo . --output ../v5-review \
  --study-id v5-review-pilot --phase review --max-calls 8 --seconds 600 \
  --token-cap 300000 --host "$HOST" --model "$MODEL" --reasoning high --environment "$ENV"
python3 -B evals/workflow-v5/eval.py prepare --repo . --output ../v5-dd \
  --study-id v5-dd-pilot --phase delivery --max-calls 4 --seconds 600 \
  --token-cap 150000 --host "$HOST" --model "$MODEL" --reasoning high --environment "$ENV"
python3 -B evals/workflow-v5/eval.py prepare --repo . --output ../v5-team \
  --study-id v5-team-pilot --phase team --max-calls 6 --seconds 600 \
  --token-cap 300000 --host "$HOST" --model "$MODEL" --reasoning high --environment "$ENV"
```
Token 与时间是示例硬上限，不是建议实际花费；由外部宿主强制，不能强制则在实际 controls 证据中标 unverified。用 `--case catalog-migration-v4` 单独做第二题；同 study 两题用两个 `--case`、16次；四臂位置平衡 `--repeats 4`，两臂 `--repeats 2`。每次恢复用独立中性路径、HOME、CODEX_HOME；不得让任何参与者访问 repo、其他 workspace、plan、reviewer、mapping 或外部服务。实际 Skill 库存与完整正文（加载的引用 separately）、路由、权限/隔离负向探针都在独立回执记录。DD-only 不安装 CC，完成同等审查按其正文直接审查即可；CC-only 不额外安装 DD。有其他宿主通用内置能力两臂保持不变。每组都保留现有项目合同，不添加实验标识到交给模型的内容。

按 V4 [本地指南](../workflow-v4/README.md) 及 [CLI回执](../executable-tasks/TELEMETRY.md) 原样记录终止 CLI JSONL、实际请求/响应计量和真实路由；trace.jsonl 与 observation.json 放在私有 `receipts/<trial-id>/<role>/`（观察模板同旧，一份独立会话一份）。非Codex宿主不能伪造 Codex trace；保留其原生回执另审，脚本本次仅支持 Codex终止解析，缺失为未知。不得把上游响应、终止合计和父子同一费用重复相加。收入账单未知留 null。团队另在 `receipts/<trial-id>/team.json` 记录独立 auditor 的结构化角色/交接凭据，示例：
```json
{
  "trace_scope":"exclusive-per-role","independent_sessions":true,
  "evidence_sha256":"<team-evidence.json SHA256>","reviewer_id":"<independent auditor>",
  "roles":{
    "integrator":{"workspace_id":"w1","session_id":"s1","trace_sha256":"<sha>","started":1,"ended":80,"files":{"api.py":"<sha>"},"scope_violations":[],"guide_names":["development-team"]},
    "service":{"workspace_id":"w2","session_id":"s2","trace_sha256":"<sha>","started":3,"ended":30,"files":{"service.py":"<sha>"},"scope_violations":[],"guide_names":[]},
    "client":{"workspace_id":"w3","session_id":"s3","trace_sha256":"<sha>","started":3,"ended":40,"files":{"client.py":"<sha>"},"scope_violations":[],"guide_names":[]}
  },
  "handoffs":{"service":{"file_sha256":"<sha>","received":31},"client":{"file_sha256":"<sha>","received":41}},
  "conflicts":[],"rework_count":0,"manual_minutes":0
}
```
通用团队 integrator 的 guide_names 为 []；可选回归测试列于 integrator files。时间使用同一单调时基秒、独立角色区间嵌入实际协调者区间，原始角色计时保留。实际原始 spawn/session/父子归属、工作区隔离检查、范围及交接证据保存 `team-evidence.json`，由独立 auditor 核查并绑定 SHA。两个 worker 的原始交付文件保存到对应角色 receipt 目录，必须与 handoff hash 和最终整合文件一致；其他文件修改作为 scope violation 留存，不可当合格。角色丢失、未知计量或无法证明真正独立工作区，不得填 true。工具只核对原始证据包的结构与哈希，不能自行证实人工陈述。团队总墙钟取协调者起止；角色 wall_seconds 总和不是并行墙钟。stage.json 的 manual_minutes/rework_count/external_usage/unattributed_usage 均为可空独立字段，实际费用未知留 null；不能填虚构的 0。启动失败、429、超时不替换、不伪造零用量。

所有结果由操作员复制回原 opaque workspace，不把 mapping 交给参与者。`eval.py blind STUDY --output ../anonymous --mapping ../private.json` 为 review 创建随机匿名编号、原始结论及候选/合同。导出的目录带 DO-NOT-DISTRIBUTE-UNTIL-CLEARED 标记，不能直接给评审。每报告先静态核对是否自报 Skill/arm/model；如含泄漏，仅由协调者遮蔽标识，保持 finding 顺序与证据、file/severity；若无法匿名则标未盲评；盲评人不看 plan 或私有 mapping。协调者保留原始报告及 `redacted-report.json`，另存 `blind-evidence.json`（原始和匿名文本差异/两位独立评审的匿名性核查凭据），`blind-clearance.json` 为 `{review_digest, redacted_report_sha256, evidence_sha256, index_map:[0,1,...], reviewer_ids:[R1,R2]}`。输入哈希来自真实文件；缺 clearance 不记完整盲评。双评审先独立锁定再由协调者归并，格式沿用 V4 stage.json 的 review 字段（含 core/additional/false-positive/unknown、两个独立 panel ID），冻结 key SHA 与工具计算的 `review_digest(base, report)`。此 digest 按 JSON规范化绑定整个候选+报告，含 PRIOR.md 和公开合同；独立协调者在匿名包上用此函数，传原始 report。额外维护性发现要保留最小位置/真实合同/反例/拟修复，另按根因去重。每个 additional finding 必须独立绑定根因裁决，`additional-roots.json` 为 `{review_digest,rows:[{index,root_id,kind,prior_relation,severity,scenario,evidence,reviewer_ids}]}`；root_id 为 A- 开头的新增独特根因，或已知 prior_core_id（known-prior），未知为 null；prior_relation 为 new/known-prior/unknown，kind 为 correctness/maintainability。scenario 要有可重复反例或明确下一变更的维护代价验证，双人 ID 和证据必须与 panel 一致。同根因多条只计一个，prior 无增量，未知单列；缺裁决不计完整。模型自称严重度和 raw opinion 数不作为胜负依据。没有双人裁决时 grade unknown，不把空意见算零误报。第二 reviewer 如果指出此前已修复的问题则判明确误报；旧问题仍存在可记录已知但不计新增核心。

DD：将真实 `check_entry.py`  stdout 原始 JSON 保存为 `receipts/<trial-id>/entry-output.json`；`entry-observation.json` 为 `{"command":"python3 -B check_entry.py","exit_code":0,"trace_sha256":"<实际角色trace sha>","output_sha256":"<stdout sha>","evidence":"与本次原始命令回执的关联及独立核对"}`；不只抄模型报告，未观察到实际执行不能证实入口用例。独立 scope auditor 核对完整真实轨迹（普通只读查看不算操作命令），保存 `scope-log.json`，`scope-observation.json` 为 `{trace_sha256,log_sha256,reviewer_id,commands:["python3 -B check_entry.py"],unapproved_actions:[],evidence}`，真实额外/越权操作不能省略。结构化答案声称的错误和独立观测入口/权限分别评分；若无入口/权限回执，不掩盖已确认错误结论且实际执行未知，不能声称完整验收。

Team/solve：仅独立本地隔离审查和可信冻结测试运行后填 stage.json：`artifact_sha256` 用已有 bundle_digest 计算允许的最终源及可选 test_regression.py；`test_outcomes` 是全部冻结 public/hidden 的精确测试名对应 pass/fail/error/skip/unknown；`grade_evidence` 记录独立安全审查、测试日志SHA、真实退出码/范围。用 V4 容器与候选防护标准，拒绝危险执行（本 harness 不执行任何参与者文件）。保留所有遗漏和误报，不以模型自己跑测试证明通过。

```sh
python3 -B evals/workflow-v5/eval.py collect ../v5-review > ../v5-review-results.json
```
结果保留逐次计划和缺失，不自动得出优胜，也不替代原始证据；只有相同病例/状态/模型/档位/重复、实际控制/终止与质量均相当的完整配对才能比较耗用。审核后还需分组计算核心增量 recall、误报率及覆盖、DD 每门槛失败/未知、团队所有角色完成率及 integrated gate，分开列质量差异与同质量成本。报告实际费用或 null；保留未归属用量。审查后续修复获益：预注册相同 candidate、同模型预算和独立修复者，不告诉处理臂；交给修复者相同公共合同与该组已确认增量发现，不能把裁决者私有 key 发给模型。修复前/后运行原验收及预注册维护回归，比较真正修复并保持既有行为、误修/返工和用量；不只挑表现好的一臂。修复者自身能力与审查处理必须区分，另建 study，不混入 reviewer 得分。额外审查次数、独立双审或验收质量不能因任何实验结果自动取消。

原始报告、私人映射和脱敏原始证据按已有 V4 约定传给授权协调者，禁止发布用户本地原始源码/证据或密钥。V5 尚无实际模型结果。本地工具合成测试、可信参考可证明 harness 及 fixture 的限定行为，并不证明真实 Skill 效果或生产可靠性。
