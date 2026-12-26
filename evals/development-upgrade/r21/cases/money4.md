# 重复入场时的计时收费

修复以下四个文件中各自的返回表达式，保留调用方和函数签名。

```python
# duration.py
def added(start, end, left, right, cursor):
    return min(end, right) - max(start, left)

# scan.py
def advance(start, end, left, right, cursor):
    return min(right, end)

# periods.py
def blocks(elapsed, free, step):
    return (elapsed - free) // step + 1

# invoice.py
def bill(count, base, rate, cap):
    return base + min(cap, count * rate)
```

停车记录按开始时间非递减到达，同一次停车可能重复上报，区间也可能重叠或有空档。只计窗口 [left, right) 内的实际占用，left 不大于 right。每次记录返回处理后的游标、累计占用时长和本次新增费用。时间与费用可能超过 2 的 53 次方。

- added 返回 [start, end) 内新增的占用时长。游标 cursor 为已覆盖的最右端，初始为 left。早于游标的部分不再累计。没有时长或结束早于开始的记录均忽略。
- advance 返回处理后的游标。只有记录与窗口有正长度交集时才将游标推进到覆盖范围的最右端，游标不能倒退。
- blocks 从累计时长 elapsed 扣除一次非负免费时长 free，返回需付费的时段数。每个时段长 step，step 为正，剩余不足一个时段也计一个，无剩余则为 0。
- bill 返回累计费用（分）。只有存在付费时段时才收一次基础费 base，每个付费时段另收 rate。合计最多收 cap，cap 为 None 表示不封顶，其他费率和上限均非负。

```python
# service.py
def parking(tariff, *visits):
    left, right, free, step, base, rate, cap = tariff
    cursor, elapsed, charged = left, 0, 0
    trace = []
    for start, end in visits:
        elapsed += added(start, end, left, right, cursor)
        cursor = advance(start, end, left, right, cursor)
        count = blocks(elapsed, free, step)
        due = bill(count, base, rate, cap)
        trace.append((cursor, elapsed, due - charged))
        charged = due
    return tuple(trace)
```

## 公开样例

```text
added(8, 13, 10, 40, 10) -> 3
added(12, 19, 10, 40, 13) -> 6
advance(11, 15, 10, 40, 19) -> 19
advance(20, 50, 10, 40, 19) -> 40
blocks(3, 3, 5) -> 0
blocks(9, 3, 5) -> 2
bill(0, 2, 4, 10) -> 0
bill(3, 2, 4, 10) -> 10
parking((10, 40, 3, 5, 2, 4, 10), (8, 13), (12, 19)) -> ((13, 3, 0), (19, 9, 10))
```

每个字段填一条 Python 3.12 表达式字符串，每条一行，限 500 个 ASCII 字符、120 个 AST 节点。只允许本函数的形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式和至少两个位置参数的 min、max。省略 return，不写注释。除明确标出的布尔值和 None，输入和正确返回均为 64 位范围内的整数，类型必须一致。

```json
{"answer":{"added":"","advance":"","blocks":"","bill":""},"ready":false}
```
