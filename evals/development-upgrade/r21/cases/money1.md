# 双向电表的月中结算

修复以下四个文件中各自的返回表达式，保留调用方和函数签名。

```python
# reading.py
def meter(units, buy, sell):
    return units * buy

# account.py
def balance(raw, change, floor, cap):
    return min(cap, max(0, raw) + change)

# rounding.py
def cent(raw):
    return (raw + 500) // 1000

# journal.py
def post(target, posted, threshold, closing):
    return target - posted if closing or target > threshold else 0
```

电费以千分之一分累计，资金账户按整分入账。读数按到达顺序执行，允许在同一账户多次结算。金额可能超过 2 的 53 次方。

- meter 返回本次电费增量。正数 units 为购电量，乘非负购电单价 buy。负数为售电量，乘非负售电单价 sell，保留负号。缺测 None 的增量为 0。
- balance 将旧账 raw 和本次增量 change 相加，再把结果限制到含两端的区间 [floor, cap]。旧账可能已越界。floor 可为负，cap 为 None 时无上限，否则不低于 floor。
- cent 将累计数 raw 换成最接近的整分，距两个整数一样近时选偶数，正负都适用。
- post 返回目标整分 target 减已入账整分 posted 的有符号差额。差额为零不记账。非零差额只有在绝对值达到非负门槛 threshold 或关账标记 closing 为真时才记账。不记账返回 None。每次读取都更新电费累计数，即使缺测也处理关账。

```python
# service.py
def settlement(account, *readings):
    raw, posted, floor, cap, threshold = account
    trace = []
    for units, buy, sell, closing in readings:
        change = meter(units, buy, sell)
        raw = balance(raw, change, floor, cap)
        moved = post(cent(raw), posted, threshold, closing)
        if moved is not None:
            posted += moved
        trace.append((raw, posted, moved))
    return tuple(trace)
```

## 公开样例

```text
meter(3, 125, 80) -> 375
meter(-2, 125, 80) -> -160
meter(None, 11, 8) -> 0
balance(6, -9, -2, 8) -> -2
balance(6, 3, -2, 8) -> 8
cent(1500) -> 2
cent(2500) -> 2
cent(-900) -> -1
post(2, 1, 2, False) -> None
post(1, 4, 3, False) -> -3
settlement((0, 0, -5000, 5000, 2), (1, 1499, 0, False), (1, 1, 0, False)) -> ((1499, 0, None), (1500, 2, 2))
```

每个字段填一条 Python 3.12 表达式字符串，每条一行，限 500 个 ASCII 字符、120 个 AST 节点。只允许本函数的形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式和至少两个位置参数的 min、max。省略 return，不写注释。除明确标出的布尔值和 None，输入和正确返回均为 64 位范围内的整数，类型必须一致。

```json
{"answer":{"meter":"","balance":"","cent":"","post":""},"ready":false}
```
