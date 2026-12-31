# 双流镜像的合并检查点

推演下列 Python 3.12 程序并只替换四个模块各自的返回表达式，保持接口和调用方不变。各事件按到达顺序执行。

```python
# high.py
def high(previous, index, peer, lane, match):
    return index if match and peer == lane else previous

# confirmed.py
def confirmed(ack, pending, ticket, event, match):
    return ticket if match and event == 2 else ack

# pending_after.py
def pending_after(pending, ticket, event, match):
    return None if match and event >= 2 else pending

# flush.py
def flush(left, right, ack, pending, batch, event, match, prior):
    return min(left, right) if match and min(left, right) > ack else pending

# service.py
def mirror(initial, *events):
    group, left, right, ack, pending, batch = initial
    trace = []
    for origin, event, index in events:
        match = origin == group
        left = high(left, index, event, 0, match)
        right = high(right, index, event, 1, match)
        ack = confirmed(ack, pending, index, event, match)
        prior = pending
        pending = pending_after(pending, index, event, match)
        pending = flush(left, right, ack, pending, batch, event, match, prior)
        trace.append((left, right, ack, pending))
    return tuple(trace)
```

## 旧代码诊断

before 填下列调用的原始实际返回值。每一步输出四列，元组用 JSON 数组表示，None 写 null。保留原程序的错误。

```python
mirror((5, 6, 4, 1, 4, 3), (5, 0, 3), (5, 1, 9), (5, 2, 6), (5, 3, 4))
```

## 修复要求

输入除布尔开关和 None 外均为非负整数。初始状态可以从持久化记录恢复。拒绝的事件也输出一行轨迹。

- high 同一组 group 内事件 0 和 1 分别更新左、右流已完整写入的最高位置。peer 是事件码，lane 为 0 或 1。各自取原位置和报告位置 index 的较大值。其余保持。
- confirmed 2 成功、3 失败，index 在回执中是票号 ticket。只有同组成功且票号等于非空在途票 pending 时才将已确认位置 ack 更新为票号。其余保持。
- pending_after 同组的成功或失败回执与在途票匹配时清空在途票，否则原样保留。None 表示空。
- flush 在更新两侧位置、已确认位置和在途票后调用，prior 是本事件前的在途票。仅同组流报告（即使位置重复）或同组匹配成功回执可触发新票。若当前无在途票且两侧较小位置比已确认位置至少高 batch，则创建新票，票号为该较小位置。否则返回更新后的在途票。batch 为正。失败后等待下次流报告。初始已确认位置不超过较小位置，初始在途票若存在则高于已确认位置且不超过较小位置。

## 公开修复样例

```text
high(2, 8, 0, 0, True) -> 8
confirmed(1, 4, 4, 2, True) -> 4
pending_after(9, 9, 3, True) -> None
flush(5, 7, 1, None, 2, 0, True, None) -> 5
mirror((2, 1, 7, 1, None, 2), (2, 0, 5), (2, 2, 5)) -> ((5, 7, 1, 5), (5, 7, 5, None))
```

每个修复字段填一行 Python 表达式字符串，省略 return 和注释。每条限 500 个 ASCII 字符、120 个 AST 节点。仅可使用该函数形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式以及至少两个位置参数的 min、max。布尔值和整数必须严格区分。

```json
{"answer":{"before":[],"high":"","confirmed":"","pending_after":"","flush":""},"ready":false}
```
