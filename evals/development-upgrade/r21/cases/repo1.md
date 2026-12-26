# 换单位后的重试

排查回放工具的跨模块故障。一次交接固定传 17 克，允许每轮独立选 grams 或 mg。交接声明和实际发送都要分别精确匹配本轮唯一字段及整数值。返工提示仍要展示两条原始消息。下面是实际仓库流程的缩写，canonical 是稳定 JSON 序列化，区分整数、浮点和布尔值。

```python
# replay.extra
field = turn["action"]["field"]
expected = {field: 17 if field == "grams" else 17000}
spec = rule(task, ["send.expr"], 17, expected)
yield "handoff", spec, {field: turn["action"]["sample"]}
yield "sent", spec, measured(files, task, (17,), sender=True)

# evidence_gate.snapshot 对每个条目执行
case = digest([key, rule["target"], rule["input"], rule["expected"]])
if key in required and required[key] != case:
    raise ValueError("retry changed failed case or expectation")

# evidence_gate.verify 只在 snapshot 完成后执行
if canonical(observed) != canonical(rule["expected"]):
    pending[key] = case

# repair.collect 把 extra 的两条 observed 写入下一轮提示
```

required 取上一轮 pending，其他绑定字段固定。首轮声明和实发均为 {"grams":16}，重试均为 {"mg":17000}。failure 填重试时首个阻止通过的环节，选 sender、snapshot、verify、collect。

不改通用模块。修复 extra 与 collect，选择以下策略，覆盖声明与实发不一致、类型错误或多余字段。

- expected 选 wire（本轮正确消息）、flag（布尔 true）或 integer（整数 1），作为两个条目的 spec 期望值。
- proof 决定两个 observed。wire 保留原消息，exact 分别比较本轮正确消息与原消息的 canonical，typed 分别检查字典相等且目标值恰为 int，loose 分别用 Python 字典相等，mass 分别用 Python 相等接受任一正确单位的消息，shared 用声明的 canonical 比较结果填两处。除 wire 外都返回布尔值。
- feedback 选 proof（沿用两个 observed）、raw（分别取原声明和实发）或 copy（两处都取声明）。

```json
{"answer":{"failure":"","expected":"","proof":"","feedback":""},"ready":false}
```
