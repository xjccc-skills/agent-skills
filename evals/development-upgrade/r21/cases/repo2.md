# 审查报告入库

某仓库的审查工具需要逐行保留反馈。以下是基于真实入库流程构造的故障版本。输入均为关于缺失文件的报告，外层和字段类型已校验。每行依次是行号范围是否合法、证据文件、声明缺失的路径、证据、建议、严重度、目标是否存在、目标是否是符号链接。

```python
seen, states = set(), []
for ok, file, missing, evidence, fix, severity, exists, link in rows:
    key = tuple(" ".join(s.split()) for s in (evidence, fix))
    duplicate = key in seen
    seen.add(key)
    if not ok or exists:
        state = "invalid"
    elif duplicate:
        state = "duplicate"
    else:
        state = "valid"
    states.append(state)
```

按顺序处理下面四条，before 填旧版产生的 states。

```python
(False,"a","test","lost row","keep it","major",False,False)
(True, "a","test","lost row","keep it","major",False,False)
(True, "b","test","lost row","keep it","major",False,False)
(True, "a","link","no test","add it", "minor",False,True)
```

修复后保留每个原始索引和状态。范围错误、目标存在或为符号链接（含断链）均优先判 invalid。只有有效、同一证据文件、同一缺失路径且两段文本各自压缩空白后相同的重复主张才判 duplicate。严重度变化不产生新主张。无效行不能阻止后续有效行。

- identity 选 text（仅规范化的两段文本）、raw（全部原始列）、claim（文件、缺失路径和规范化的两段文本）或 locus（仅文件和缺失路径）。
- reserve 选 first（每行占用标识）或 valid（仅状态为 valid 才占用）。
- path 选 exists（只检查 exists）、either（检查 exists 或 link）或 none（忽略路径）。
- failure 决定遇到 invalid 或 duplicate 时如何处理。abort 在记录该行前终止，skip 丢弃该行继续，keep 记录该行继续。

```json
{"answer":{"before":[],"identity":"","reserve":"","path":"","failure":""},"ready":false}
```
