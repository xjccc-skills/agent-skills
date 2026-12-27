# R21 · 三组盲测与本机评分

本轮[正式成绩与回执](results/REPORT.md)固定在 `547e04b`。请在本目录用 `python3 -B results/replay.py` 恢复归档分数。旧命令会读取工作树当前的候选入口。新一轮请使用 [R22 指南](../r22/README.md)。

目标是检验按需提供开发指南，能否减少审查误报、遗漏和返工，同时控制每份正确答卷的成本。[R20 实测](../r20/results/REPORT.md)有 99 组可比数据，B 通过 98 份、C 通过 96 份。C 的总 Token 下降 2.18%，每份正确答卷只省约 0.15%。本轮换用 20 道新题，不能把两轮分数直接相减。

## 先试一题

在 PR #8 的完整工作树中操作。需要 Python 3.12 标准库和 SQLite，不用安装技能。主持人保管代码和输出目录。参与者只看各自的一张匿名题面。默认串行，每轮使用全新会话。

```sh
cd evals/development-upgrade/r21
python3 -B -m unittest discover -p 'test_*.py'
python3 -B ../r20/results/replay.py
python3 -B r21.py list --host codex
```

以上不生成答卷。下面的 **run 和 resume 会调用客户端**，可能使用订阅额度或产生费用。先核对清单。输出目录须在仓库外，每个新批次使用新目录。三个示例按需要选用，试跑单独保留。

```sh
python3 -B r21.py run --host codex --all --tasks review1 --retry --out ~/r21-smoke
python3 -B r21.py run --host codex --all --retry --out ~/r21-pilot
python3 -B r21.py run --host codex --all --suite full --repeats 3 --retry --out ~/r21-full
```

| 范围 | 每款首答 | 9 款首答 | 9 款含返工上限 |
| --- | ---: | ---: | ---: |
| 单题单轮 | 3 | 27 | 54 |
| 默认小样，每类首题一轮 | 18 | 162 | 324 |
| 全卷单轮 | 60 | 540 | 1,080 |
| 全卷三轮 | 180 | 1,620 | 3,240 |

可用 `--models` 后接实际型号代替 `--all`，或用 `--tasks review4 money2 db3` 选题。正式运行前固定清单、客户端、推理设置、轮数、返工策略和并发。先确认试跑没有宿主异常、缺卷和截断，并抽查匿名题面与用量回执，再决定是否扩大。不要将试跑混入正式成绩或根据已见结果挑题。

## 本机客户端与手工收卷

- **Codex** 用本机 CLI 的可见且支持 API 的目录。若不支持列举，直接给 `--models`。每次使用临时空目录、独立只读会话，忽略用户配置与项目说明，拒收工具活动。可选 `--effort high` 复用 R20 的设置，仅在所选型号都支持时指定。未指定时使用宿主默认值。目录可能对应远端推理，回执只能证明请求名。
- **Ollama** 只访问本机 127.0.0.1 的 11434 端口，禁代理及跳转，不下载权重。建议在空闲服务上启用 `OLLAMA_NO_CLOUD=1`。跳过远程、云端与非生成入口，逐次校验权重摘要。每次独立请求，温度 0，上下文 16384，生成上限 2048，结束请求卸载。检查实际上下文能容纳最长试卷及返工。服务静默截断输入时应单列该批次。
- **自定义命令** 适合其他本机客户端或路由。只选自己的可信可执行文件。程序在临时空目录运行，接收一个型号参数，从标准输入读 UTF-8 题面，标准输出只写原答，调用失败返回非零。程序负责独立会话、无工具、同参数和完整响应。程序摘要写入计划，每次调用前核对。没有原生 Token 回执。

```sh
python3 -B r21.py list --host ollama
python3 -B r21.py run --host ollama --all --retry --out ~/r21-local
python3 -B r21.py run --host command --program /path/to/adapter --models m01 m02 --retry --out ~/r21-cli
```

手工或只支持聊天窗口的客户端可按下列方式制作试卷。默认先做每类一题，完整三轮加 `--suite full --repeats 3`。

```sh
python3 -B r21.py prepare --models m01 m02 --out ~/r21-chat
```

1. 按 `queue.csv` 顺序，为每份卷开新会话。关闭额外记忆、自动技能和工具。仅粘贴或上传相应的 `papers/<编号>.md`。不要提供仓库、计划、题号、其他答卷和本页。
2. 按队列表中答案路径逐字保存回复到 `answers/<编号>.json`。保留代码围栏、拒答、错误。不要代改或重交。缺卷留空缺。手工仅单次作答，用量和耗时留空。
3. 运行 `python3 -B r21.py score ~/r21-chat`。保留原目录、客户端版本、模型别名对应关系和设置。仅在收卷结束后揭盲。

## 三组如何发题

| 组别 | 附加材料 |
| --- | --- |
| A | 无 |
| B | [主线 f96f8ff](https://github.com/xjccc-skills/agent-skills/tree/f96f8ffaa5517c932e8d56be015ee35e8b20295f) 的[三个入口全文](../r20/stable/) |
| C | 当前工作树中与任务对应的入口和必要参考页，按下表固定 |

日常使用时，由宿主或执行者依据请求、风险和阶段选择入口，有需要才打开对应参考页。已加载的内容不重复读。盲测禁用外部读文件，[发题器](protocol.py)按题面工作预先选好材料并完整内嵌。不会根据模型、正确答案、分数或返工情况换指南。每张卷的文件清单、UTF-8 指南字节数和题面摘要记录在私有 `plan.json` 的 `materials`。可复核的是附带文字的效果，无法据此认定宿主实际自动加载、团队委派或生产发布能力。

| 题号 | 主要检查 | C 组加载内容 |
| --- | --- | --- |
| review1–4 | JavaScript、Python、SQLite、C++ 的单处改动，包含等价重构与历史缺陷 | [审查入口](../../../clean-code/skills/clean-code/SKILL.md)和[回归取证](../../../clean-code/skills/clean-code/references/regressions.md) |
| money1–4 | 双向电费、分成、授信、计时收费 | [交付入口](../../../development-delivery/skills/development-delivery/SKILL.md)、审查入口、[金额与约束](../../../development-delivery/skills/development-delivery/references/invariants.md) |
| async1–3 | 迟到回调、乱序分片、删除通知 | 交付、审查、[状态与副作用](../../../development-delivery/skills/development-delivery/references/state-and-effects.md) |
| db1–3 | 快照重建、断点续传、外键换表 | 交付、审查、[兼容与恢复](../../../development-delivery/skills/development-delivery/references/compatibility-and-recovery.md) |
| repo1–3 | 仓库中的单位交接、审查入库、修复预算 | 交付、审查。仅 repo1 加载[协调入口](../../../development-team/skills/development-team/SKILL.md)与[交接核验](../../../development-team/skills/development-team/references/integration.md)，仅 repo3 加载[失败复查](../../../development-delivery/skills/development-delivery/references/recheck.md) |
| proof1–3 | 客户端升级、双库切换、多语种发布 | 交付入口和[证据判断](../../../development-delivery/skills/development-delivery/references/decisions.md) |

同型号、同题、同轮的三张卷只改变指南，题面、格式、验收、返工上限保持一致。随机起步，按型号和题目错开，三轮中各组在每个位置出现一次，六轮覆盖六种顺序。不向模型透露组别和评分器，指南仍可能暴露实验意图。只有一道题加载协调入口，不能单独推断团队收益。

## 中断与复核

自动运行默认每次一个型号。确认容量后可用 `--jobs 2` 让两个型号并行，同一型号始终串行。中断后先确认旧进程已停止，保留整批目录，包括 `issued/`。下例只继续未签发的卷，允许降低并发。命令模式须再次指定原可信程序。不要对他人提供的目录运行 resume。

```sh
python3 -B r21.py resume --host codex --out ~/r21-full --jobs 1
python3 -B r21.py score ~/r21-full
```

每卷请求前先标记，已经签发的卷即使异常、中途退出或返工未完成也不自动补发。原始回复与回执各自先写临时文件，再替换。宿主异常只记录有限类别，不保留异常正文。首次无用量回执或返工用量不全时，该卷总 Token 留空。不要删除失败记录。若需复测，另开完整批次。

`score` 只离线重建评分表。它检查计划、发题队列、试卷、代码指纹、自动回执及返工提示摘要。改动影响实验的文件后请切回原提交重算。校验用于发现漂移，不能认证宿主身份。退出码 0 表示所有卷均可判分，仍可能有答错。缺失、错误、无效、截断或复核失败时返回非零。复核失败时勿使用之前的表。

## 评分与解读

全卷有 **54 项公开检查和 96 项独立检查**。每题必须所有检查都通过才记一份正确，按卷等权。审查题逐项核对真实差异及样本证据。状态题用受限表达式解释器验证四个函数及整条调用链。迁移题在隔离的 SQLite 中实跑固定操作。仓库题来自[固定源码片段](repo_migration.py)，第一题重现历史问题，另两题人为注入故障。交付题核对收据集合及放行结论。评分不执行提交的任意程序或 SQL。

自动返工需指定 `--retry`。仅格式无效或公开检查失败时提供一次纠正机会，按同一题面、原答前 4096 字符与格式提示或未过的公开检查名重新请求。独立失败、宿主错误和截断不触发返工。最终成绩采用末次答卷，不择优。答卷中的 ready 是自评，和交付题中的 release 分开计分。

| 先后 | 报表 | 如何读 |
| --- | --- | --- |
| 1 | totals.csv | 每个型号和分组的计划分母，保留错误、缺卷、截断、无效卷。检查首次和末次通过数 |
| 2 | paired.csv | 同型号、同题、同轮的三卷只要有缺卷或宿主错误就整组排除。无效及截断计失败。看 C 相对 B 和 A 的胜负、通过率差及排除数，平局为配对数减胜负数 |
| 3 | breakdown.csv | 完整三元组按总体、型号、题类、单题、轮次分开统计。对比首次和含返工的总 Token、累计秒数、每份正确答卷的成本。缺计量或零成功时相应成本留空 |
| 4 | summary.csv | 每卷首末检查和计量。回查误报、漏报、错误放行、错误拦截、自称完成却未过、仅公开通过及丢失的检查 |

有效返工要求已过项严格增加且无退步，完全修复另计 recovered。曾通过的检查在返工后丢失记为退步，返工无效或截断时视为丢失原有通过项。错误和缺卷单列。审查漏报包括缺失正确差异证据，误报按无新增回归的位置计次。检查级计数只在可判分卷上解释。

先比较 C 对 B 的完整配对正确率、误报和错误放行，再看返工及每份正确答卷的消耗。Token 为输入加输出，缓存和推理子项不再叠加。耗时包含客户端启动及等待，并发累计秒数不等于墙钟时间。重复作答、题型和模型之间存在相关性。小样只检查流程，未做正式实测前不宣称提效。
