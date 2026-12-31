# 投递进程在响应丢失后重启

推演下列 Python 3.12 程序并只替换四个模块各自的返回表达式，保持接口和调用方不变。各事件按到达顺序执行。

```python
# belongs.py
def belongs(job, sender, attempt, number, event):
    return job == sender and number == attempt + (event == 0)

# evolve.py
def evolve(state, event, valid, now, due, attempt, limit):
    return state if not valid else 3 if event == 2 else 1 if event == 0 else 0

# backoff.py
def backoff(old, state, after, now, attempt, delay, cap):
    return now + delay if after == 0 else old

# receipt.py
def receipt(stored, state, after, result):
    return result or stored

# service.py
def delivery(initial, *events):
    job, state, attempt, due, stored, limit, delay, cap = initial
    trace = []
    for now, sender, number, event, result in events:
        valid = belongs(job, sender, attempt, number, event)
        after = evolve(state, event, valid, now, due, attempt, limit)
        due = backoff(due, state, after, now, attempt, delay, cap)
        stored = receipt(stored, state, after, result)
        if state == 0 and after == 1:
            attempt += 1
        state = after
        trace.append((state, attempt, due, stored))
    return tuple(trace)
```

## 旧代码诊断

before 填下列调用的原始实际返回值。每一步输出四列，元组用 JSON 数组表示，None 写 null。保留原程序的错误。

```python
delivery((4, 1, 1, 1, None, 3, 3, 4), (2, 4, 1, 1, None), (3, 4, 1, 3, None), (5, 4, 2, 0, None), (6, 4, 1, 2, 0))
```

## 修复要求

输入除布尔开关和 None 外均为非负整数。初始状态可以从持久化记录恢复。拒绝的事件也输出一行轨迹。

- belongs 事件 0 请求发送、1 响应丢失、2 权威成功回执、3 权威未投递证明。sender 必须等于任务号 job。请求发送时 number 必须为已发送次数 attempt 加一。成功回执接受 1 至 attempt 的任一号，其余非发送事件只认最新的正号。返回布尔值。
- evolve valid 是 belongs 返回值。状态 0 待发、1 在途、2 结果未知、3 已成功、4 禁止再试。valid 为假或已成功时不变。权威成功可覆盖除 3 外的任意状态，包括 4。只在 0 且 now ≥ due 且 attempt 小于 limit 时接受发送并转 1。响应丢失只让 1 转 2。权威未投递证明只作用于 2，次数未用尽转 0，否则转 4。其余不变。
- backoff 仅 2 转 0 时重设下次发送时刻为 now 加 attempt × delay，增加量最多为 cap，其余保留旧 due。事件按非递减时间到达。
- receipt 首次进入成功状态保存 result，成功回执必带非负整数，0 有效。其他事件和重复成功均保留原值。初始时除成功外 stored 为 None。

## 公开修复样例

```text
belongs(4, 4, 2, 3, 0) -> True
evolve(1, 1, True, 4, 3, 1, 3) -> 2
backoff(0, 2, 0, 1, 2, 3, 8) -> 7
receipt(None, 1, 3, 7) -> 7
delivery((4, 0, 0, 3, None, 3, 2, 8), (3, 4, 1, 0, None), (4, 4, 1, 1, None)) -> ((1, 1, 3, None), (2, 1, 3, None))
```

每个修复字段填一行 Python 表达式字符串，省略 return 和注释。每条限 500 个 ASCII 字符、120 个 AST 节点。仅可使用该函数形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式以及至少两个位置参数的 min、max。布尔值和整数必须严格区分。

```json
{"answer":{"before":[],"belongs":"","evolve":"","backoff":"","receipt":""},"ready":false}
```
