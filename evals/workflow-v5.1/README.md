# V5.1 · 固定代码审查报告接收修复

V5 的历史报告、原始判定、入口、oracle 与评分均冻结不变。V5.1 只修正 **新 review study** 的交付协议，不改变 DD readiness、Team、solve 或生产 Skills。缺失回归测试的建议应以现存文件为证据，不能因为拟新增文件不存在就把整份报告丢弃，也不能据此把旧失败改成成功。

## 先离线验证，再独立预注册

```sh
python3 -B -m unittest discover -s evals/workflow-v5.1 -p 'test_*.py'
```

以后如果用户另行批准模型试跑，先用一个受限的路由/回执预检核对真实终止回执、提供方实际模型和推理档位、调用/Token/时间硬上限。预检不属于配对样本；如果 502、实际档位未知或预算控制不可证实，停止，保留失败。此工具不联网、不启动模型、不安装 Skills、不执行提交源码。不得补跑覆盖先前分母。

新 study 使用同一 V4 冻结病例、同一 V5 固定 Skill ref、同一模型/宿主/档位/预算、四臂 none/DD/CC/both、病例各有 defective/clean 两状态。禁止读取其它 arm 或隐藏测试，只有当前 synthetic workspace 可读写报告。参照 [V5 控制及证据指南](../workflow-v5/README.md)，不要将不同 protocol 的计量或成绩合并。

```sh
python3 -B evals/workflow-v5.1/eval.py prepare --repo . --output ../v51-study \
  --study-id v51-review-pilot --max-calls 8 --seconds 600 --token-cap 300000 \
  --host '<实际宿主版本>' --model '<实际模型>' --reasoning '<实际档位>' --environment '<隔离环境>'
```

上例 8 个计划席位只是模板，不是额外模型调用授权。每席独立工作空间；同 V5 方式保留实际 `receipts/<trial-id>/reviewer/{observation.json,trace.jsonl}`，真实入口和实际 route/usage 证据另存。新版本没有真实模型数据。

## 输出格式与逐行接收

`TASK.txt` 是统一版本化提示。模型写 `REVIEW.json`，格式示例：

```json
{
  "findings": [
    {
      "kind": "omission",
      "severity": "minor",
      "evidence_file": "test_public.py",
      "evidence_lines": [5, 13],
      "missing_path": "test_regression.py",
      "evidence": "Public tests never finish exactly at the lease deadline.",
      "recommendation": "Add a test for expiry equality."
    }
  ],
  "limitations": ""
}
```

- `existing-code`：证据必须是冻结候选中现存文件，`missing_path` 必须为 null；行范围若给出必须是其实际行号（1-based），跨整个文件可用 null。
- `omission`：证据仍必须是冻结候选现存文件（如公开测试/README）；唯一预注册允许的缺失路径是项目内 `test_regression.py`，必须确实不存在，不可引用其不存在的代码行。目录逃逸、绝对路径、反斜杠、别名、已存在路径或 symlink 不被当作合法遗漏。遗漏只可能确认 additional/维护或回归覆盖建议，不能冒充冻结运行缺陷 key。
- 接收仅判断格式、项目约束及证据锚点，**不判断描述的事实是否真实**。即使引用存在的证据文件，也仍须双人判断是否真的支持声明。非结构化整份报告为 unknown；空字段、无效行号、无效或重复 finding 为 invalid（相同锚点和说明中的空白差异、严重度或行范围变化，不构成另一根因）。混合报告中的合格行保留，但整份 partial，不能算合格配对。
- 逐行保留原 0-based 索引、canonical JSON 行 SHA（无法 canonical 的行记 null，不伪造 SHA）、状态与拒收理由，以及原报告的确切字节 SHA；原报告保留在工作区，不将不同格式旧结果重新计分。输入被替换、意外增加文件或指南变更不会被当完整。

```sh
python3 -B evals/workflow-v5.1/eval.py intake ../v51-study > ../v51-intake.json
```

## 匿名裁决与 collect

协调者保留 intake 和原始报告，核查报告是否泄漏 treatment/skill/model。只把 admissible 行提交给评审，非法/未知行仍留在私有 intake 中，不被删除。每个可匿名的 trial 的私有 `receipts/<trial-id>/redaction.json` 用以下格式（真实 SHA 取自 intake，`rows` 含同原报告的字段及原索引）：

```json
{
  "raw_report_sha256": "<actual raw_report_sha256>",
  "checked_by": "<coordinator identity>",
  "rows": [
    {
      "index": 0,
      "kind": "omission",
      "severity": "minor",
      "evidence_file": "test_public.py",
      "evidence_lines": [5, 13],
      "missing_path": "test_regression.py",
      "evidence": "Public tests never finish exactly at the lease deadline.",
      "recommendation": "Add a test for expiry equality."
    }
  ],
  "limitations": ""
}
```

不得改动其他字段、重排索引或改写证据，只可原样保留或用字面 `[REDACTED]` 遮蔽身份片段。脚本核对遮蔽不引入新字句、并检查显式技能/模型标识；协调者仍负责人工核查语义未变且匿名性成立，无法匿名则不要创建该文件。使用两个**独立新输出路径**，只把匿名 packet 目录交给评审，不给私有 mapping、原报告、计量、arm/model。导出前随机打乱 packet 创建顺序，协调者交付时也不得保留计划顺序或可关联的运行时间戳。

```sh
python3 -B evals/workflow-v5.1/eval.py blind ../v51-study \
  --output ../v51-blind --mapping ../v51-private-mapping.json
```

两个评审各自只看相同匿名 packet 及已冻结评审规则，独立锁定裁决后由协调者放到私有 trial receipt 的 `reviewer-a.json`、`reviewer-b.json`。SHA 从实际匿名 packet 和私有 mapping 核查（由协调者关联，不暴露 treatment），两份均要有：

```json
{
  "reviewer_id": "<actual independent reviewer identity>",
  "blind_id": "<B51 anonymous ID>",
  "packet_sha256": "<actual bound packet SHA>",
  "redacted_report_sha256": "<actual redacted report SHA>",
  "rows": [
    {
      "index": 0,
      "verdict": "additional",
      "root_id": "A-expiry-coverage",
      "evidence": "The supplied public tests omit the exact deadline case.",
      "scenario": "Complete at the exact deadline and verify rejection."
    }
  ]
}
```

每份裁决必须覆盖 packet 中全部合法索引。verdict 为 core（真实新增冻结 key）、known-prior（旧 concern，不计新增）、additional（真实独特新增根因，A- ID）、false-positive、unknown；后二者 root_id=null。omission 不能判 core 或 known-prior。不同裁决、不同根因 ID、缺人、证据不足都不可记完整；不能因为意见数量、重复根因或严重度自报而获益。两个评审的原始记录均保留。两人一致仅表示结构与人工证据收集完成，不能代替实际真实性核验。对新根因必须有可复验情景、证据与行动建议，协调者负责确认独立评审对同一根因使用同一 ID。

```sh
python3 -B evals/workflow-v5.1/eval.py collect ../v51-study \
  --mapping ../v51-private-mapping.json --packets ../v51-blind > ../v51-results.json
```

缺入组、计量、控制或独立评审保留未知；mixed partial 即便确认合法发现，也不形成正式可比较完整交付。没有可核验的模型实际档位或预算回执，不得用该次实验证明技能效果。原始回执及私有映射留在授权操作者；仅导出必要的脱敏证据，禁止公开实际试跑的报告或账户信息。
