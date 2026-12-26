# Workflow v4 · 更复杂场景、多模型与测试有效性（前瞻，不是新实测）

这是独立的 **v4** 实验目录，使用独立 study ID（必须 `v4-` 开头）、trial ID（`V4...`）、准备/盲包映射 schema 4、v4 冻结病例和评分门槛。不改 v2/v3 的代码、冻结病例、Skills 正文或已有成绩；v3 固定评审 B 发生的旧结构拒收仍然是旧拒收，**不追溯补分**。本轮两个新病例和八个合成变异已运行可信自检，未调用模型，未执行用户提交代码。沿用旧 CLI 逐响应/终止回执格式和同样的两个待测技能版本（完整 `f96f8ffaa5517c932e8d56be015ee35e8b20295f`，精简 `25d4adb62fcc6127b623df0c6c757441b8178015`）；v4 runner 是独立协议快照以保持旧流程可复现。

## 背景数据（独立描述，不合并、不作因果或费用结论）

此前 v3 room-transfer 两组单题各一重复，全部三臂 14/14、10 严重门槛全部通过；测试满分尚不能证明代码质量一致。

| 已完成的模型/档位（本地证据） | 无待测 Skills 总/非缓存输入 Token | 完整总/非缓存输入 Token | 精简总/非缓存输入 Token |
|---|---:|---:|---:|
| gpt-6.3-astra/high | 127,477 / 16,822 | 196,427 / 34,070 | 164,275 / 29,618 |
| gpt-6.2-sol/high | 138,795 / 30,778 | 191,902 / 43,518 | 173,175 / 47,420 |

强档仅已有协调包；中档脱敏回执已核对，原始未脱敏源及实际账单均不在此仓库。两个模型分别报告，实际费用未知，不把 token 当金额。已有数据不能作为新 v4 样本，也不发布本地源码或日志。

## 两个新病例

| 新病例 | 真实风格复杂风险（标准库合成，不触及真实系统） | 初始固定验收 | 独立维护需求 |
|---|---|---|---|
| export-resume-v4 | API、任务服务、输入模型、状态仓储；确定性时钟的异步调度模拟，租约失效、旧 worker 回执、重复 claim/finish、原子失败和返回对象隔离 | 3 公开 + 18 隐藏，18 严重门槛；seeded reviewer 7 核心 | 取消生命周期，新增 5 用例 |
| catalog-migration-v4 | API、迁移服务、旧版模型、原子快照存储；迁移顺序/身份完整、保留旧元数据、幂等不写、旧版本兼容、失败恢复、编辑版本冲突 | 3 公开 + 14 隐藏，14 严重门槛；seeded reviewer 8 核心 | 新标签兼容旧快照，新增 6 用例 |

这里的 clock 和持久化 commit 是可控合成模型，不是真实并发 worker、SQLite/磁盘或生产迁移；不能外推生产可靠性。可信 starter 公开 6/6、隐藏 9/32（22 断言失败 + 1 错误）；参考 38/38，维护参考 49/49。每题 4 个预注册单点合成变异均由自己的隐藏 witness 断言捕获，公开测试保持通过。8 个变异不是8个模型样本。

## 预注册、分阶段额度与模型

| 阶段 | 预先限定的最大模型调用 |
|---|---|
| 0 可信自检、隔离验证、账单及路由检查 | 0 |
| 1 两题×三臂×2 模型×1重复 | 12；第三模型独立扩展+6，总18；只做难度/流程 pilot |
| 2 预注册平衡确认：两题×三臂×3重复 | 单模型18；两模型36，第三模型+18=54；仅在 pilot 后另行确认额度并冻结独立 plan |
| 独立固定候选 review：两个病例、defective+clean、三臂 | 每模型12次单重复，单列；不算 solver |
| 独立固定参考 maintain：两个病例×三臂 | 每模型6次单重复，单列 |
| 配对实际维护或 reviewer | 预先指定病例/重复号的完整三臂，另设次数和成本；不能只挑最好的代码 |

先用已核验的强/中档模型名与 high（依宿主真实可用档位），第三个选**实际可核验**的另一系列或成本档模型；不要凭别名假定路由、费用或模型品质。每个模型、角色、重复批次独立 study 与固定 600 秒墙钟，冻结宿主/环境/预算/输入与 plan/preparation 哈希。三重复使用三个循环排列随机化，三臂早中晚各一次；六重复六排列齐。同一计划不得按结果删组/换题/重跑成功替换失败。pilot 独立不事后混进正式分母；同一模型、病例、重复、角色、实际加载与预算才匹配。新模型/角色的真实调用前再确认成本；不自动运行。没有提供账单时金额 null。

建议主要判据是每次计划可用交付概率、硬门槛、独立双盲静态质量及同质量完整匹配的成本；再比较真正有效的回归测试、维护挑战、返工/工时。记录所有未归属用量、外部费用未知。发现天花板则报告事实，不事后修改 oracle 或降低门槛。

## 本地入口（所有命令除明确的模型运行或本地容器测试外均离线）

从已授权 clone 创建单独 worktree；冻结实际 checkout 提交 SHA：
```sh
git fetch origin refs/pull/8/head
git worktree add --detach ../agent-skills-v4 FETCH_HEAD
cd ../agent-skills-v4
git rev-parse HEAD
python3 -B evals/workflow-v4/verify_fixtures.py
python3 -B -m unittest discover -s evals/workflow-v4 -p 'test_*.py'
```

单个模型的最初 6 次准备（两题×三臂）：
```sh
MODEL='替换为实际验证的模型名'
EFFORT='high'
HOST_LABEL="$(codex --version)"
ENV_LABEL='固定、实际核验的隔离配置'
python3 -B evals/workflow-v4/workflow_eval.py prepare \
  --repo . --output ../v4-strong-pilot --study-id v4-strong-solve-pilot \
  --role solve --repeats 1 --max-calls 6 --seed 20261225 --budget-seconds 600 \
  --decision-rule 'feasibility and difficulty only; no superiority claim' \
  --host "$HOST_LABEL" --model "$MODEL" --reasoning "$EFFORT" --environment "$ENV_LABEL"
```
中档及第三模型分别改 MODEL、study-id、output，保留 case/seed/effort/环境预算对照。正式阶段设 `--repeats 3 --max-calls 18`。准备单题可指定 `--case export-resume-v4` 或 `catalog-migration-v4`，但正式计划不得择优改分母。review 的 defective 与 clean 分别建 `--role review`、`--role review-clean` 独立 cohort；它们的 solver 可见任务提示一样，盲包不写 clean 标志。maintain 单独 `--role maintain`。两个待测技能确实加载才记 verified；重连、部分正文、库存污染、真实模型无法核验均显式未知/不合格。

在实际已验证的隔离环境运行每个 trial，**不要把本 repo、reviewer、其他 workspaces、plan、mapping 或 mutation 目录交给模型**。实际单 trial 复制到不含 arm、角色、clean/defective、模型或真实 study id 的中性目录名、cwd、HOME/CODEX_HOME；收据保留在隔离区及 fixture/repo 之外。模型 prompt 不含控制组标记。按 [v3 本地采集手册](../workflow-tasks/README.md) 第2节和 [原始 CLI 回执协议](../executable-tasks/TELEMETRY.md) 等效执行，把脚本路径改为 `evals/workflow-v4/workflow_eval.py`。实际 sandbox/网络、fresh HOME、负向访问、任务与技能库存和正文加载、真实请求响应模型/推理、终止事件和逐响应计数均记录；只有本机允许的模型调用，不由准备脚本启动。600秒须外层强制，`time` 不是 timeout。收集结果、孤立临时日志、真实账单/未归属数据单列。只执行已授权调用。

## 固定 reviewer 证据和对照

reviewer 只写 `REVIEW.json`，每条含 severity、file、evidence、recommendation，文件路径可引用实际四模块、候选公开 `test_public.py`/README、可见 diff；不可引用不存在文件。覆盖缺口允许作为真额外发现，不因不在冻结 key 里被自动判误报。两个独立裁决者（盲于 arm/model/usage）锁定原始意见后，按实际输出顺序填 stage：
- `reviewer_panel`: 两个匿名独立裁决者 ID；`reviewer_adjudications` 每条 `{"index":0,"verdict":"core|additional|false-positive|unknown","core_id":null,"evidence":"具体文件/契约/可重复证据","reviewer_ids":["R1","R2"]}`。
- `core` 仅对应冻结 key ID，重复指同 ID 按唯一 core 计；`additional` 是真实但不在 key 的可证发现，不加核心召回，不计误报；`false-positive` 是两个独立评审已有具体反证；未确认、冲突或缺评审用 `unknown`，不能改写成误报。
- stage.reviewer_findings 是唯一核心命中 ID 数组，reviewer_false_positives 只计明确误报，reviewer_rubric_sha256 是冻结 reviewer key SHA，grade_evidence 是独立裁决依据与本次代码 hash。核心 recall 分母始终为冻结7/8项，observation.quality.passed/total 对应已确认核心命中/冻结分母；尚有 unknown 时 serious_errors 必须 null，未确认核心不能称确定漏报。独立报告 confirmed_missing_core 或 unconfirmed_core。
- clean reference 的核心分母不适用，observation.quality 必须 null，不制造 0/0 分。报告 clean 控制误报/真额外发现/unknown、complete/partial/absent；核心 N/A 不是评分缺失；如果没有两独立裁决者，不把空 findings 当成已证明零误报。缺正式质量不得作为完整等质量成本。旧 v3 reviewer B 的历史拒收不被本协议补分。

## 独立候选回归测试有效性（本地审查后才允许执行）

首先按下节封存匿名 solver 代码；协调者在隔离环境人工审查候选四模块及 test_regression.py，排除危险代码、数据泄漏、测试 monkeypatch/伪造结果、网络/子进程及外部依赖。没有 test_regression.py 的样本记 unknown。不要把此评价器、参考答案、mutation/其它代码、或私有 mapping 给 solver。

```sh
BLIND_ID='<按照预注册完整块选择，不按质量选择>'
python3 -B evals/workflow-v4/mutation_eval.py prepare "../v4-blind/$BLIND_ID" \
  --output "../v4-mutation-$BLIND_ID"
```
生成 candidate/reference 和4个 frozen 单变异目录、manifest 各文件 SHA。每次只执行单份隔离目录，把 candidate-authored tests 原样放在 own solution、clean reference、各 mutant；包含原公开测试供 import，但只运行 test_regression。先验证 own 和 clean reference 都成功、测试名相同，才可计算变异有效性。若不具可移植性，不把 clean 失败当捕获 bug；错误/超时/缺失独立分类。固定变异每题四个，可信自检保证 hidden witness 确实断言失败、public 仍通过。

仅在本地操作者独立安全审查完成、确认可信已存在 Docker 镜像 exact `sha256:<64hex>`、明确批准该特定 candidate/tests 后运行。不得在云服务上执行上传的候选/测试，不允许未知镜像、Docker socket、秘密、宿主其他目录或网络访问。清除文件由协调者在外部创建：
```json
{"approved":true,"artifact_sha256":"<manifest artifact hash>","test_sha256":"<manifest test hash>","manifest_sha256":"<manifest.json SHA256>","image":"sha256:<trusted image ID>","review_evidence":"<独立安全审查记录>"}
```
```sh
python3 -B evals/workflow-v4/mutation_eval.py run "../v4-mutation-$BLIND_ID" \
  --image 'sha256:<trusted-local-image-ID>' --clearance '../clearance.json' \
  --receipt "../v4-mutation-receipt-$BLIND_ID" --timeout 30 --ack-local-cleared
```
每次容器只挂单份合成目录只读，禁止网络、cap drop、nonroot、内存/CPU/PID/时限，限制输出捕获1MiB；不拉镜像，不调用模型。容器不是绝对信任边界，未审查或无符合条件环境时停在 prepare。保存真实退出码、日志 SHA、测试名和结果、manifest/approval SHA；候选可能干扰自身 Python 测试，不声称这些日志独立证明所有运行事实。mutation kill = 两个 baseline 均全过、实际测试集合一致、变异出现断言失败且无 error/skip；survive=全过；baseline失败、error/skip、执行异常/缺失、timeout 单列；报告有效命中率及全计划分母，不把无效结果当捕获。返回 mutation manifest/结果/每份日志/clearance（先脱敏、留哈希映射），此阶段目前独立回传、未自动汇入 coordinator.zip；不把分母与功能测试数相加。容器执行路径已编写但本次没有执行 Docker 或任何参与者代码，仅验证可信变异与工具合成测试。

## 封存和回传

```sh
STUDY='../v4-strong-pilot'
python3 -B evals/workflow-v4/workflow_eval.py blind "$STUDY" \
  --output ../v4-blind --mapping ../v4-mapping.private.json
python3 -B evals/workflow-v4/workflow_eval.py collect "$STUDY" --markdown
python3 -B evals/workflow-v4/workflow_eval.py pack "$STUDY" \
  --blind ../v4-blind --mapping ../v4-mapping.private.json \
  --output ../v4-coordinator.zip --ack-coordinator-only
```
按 v3 手册收集实际测试日志、脱敏 raw CLI trace/终止、route、loading/inventory、隔离、真实计时、账单、私有映射及独立双盲评分（`--scores`），由最终协调者关联。评审者只能看到各自一个匿名产物/契约，不看到真实 arm、model、顺序或 usage；分数无证据必须 null。配对实际维护用 `followup` / `collect-followup`，接口同 v3 但准备/评分限新病例和冻结维护契约；修复后复跑原验收+新增验收，返工/人工时间/用量单独记录。原始用户资料不入仓库。所有真实运行、费用及代码评审待本地用户完成及后续核验。
