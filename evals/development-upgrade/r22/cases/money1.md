# 月租按用量重算

推演下列 Python 3.12 程序并只替换四个模块各自的返回表达式，保持接口和调用方不变。各事件按到达顺序执行。

```python
# quantity.py
def quantity(used, delta, replace, ceiling):
    return max(0, min(ceiling or used + delta, used + delta))

# rent.py
def rent(used, free, width, low, high):
    return max(0, used - free) * low + max(0, used - width) * high

# rebate.py
def rebate(gross, bps, limit):
    return min(limit or gross, (gross * bps + 5000) // 10000)

# allow.py
def allow(movement, wallet, locked):
    return not locked and movement < wallet

# service.py
def invoice(account, *events):
    used, billed, wallet, free, width, low, high, ceiling = account
    trace = []
    for delta, replace, bps, limit, locked in events:
        proposed = quantity(used, delta, replace, ceiling)
        gross = rent(proposed, free, width, low, high)
        due = gross - rebate(gross, bps, limit)
        movement = due - billed
        if allow(movement, wallet, locked):
            used, billed, wallet = proposed, due, wallet - movement
        else:
            movement = None
        trace.append((used, billed, wallet, movement))
    return tuple(trace)
```

## 旧代码诊断

before 填下列调用的原始实际返回值。每一步输出四列，元组用 JSON 数组表示，None 写 null。保留原程序的错误。

```python
invoice((5, 12, 8, 2, 2, 3, 5, 7), (2, False, 2000, 2, False), (3, True, 5000, 0, True), (-4, False, 0, 1, False))
```

## 修复要求

除布尔开关、None 和明确允许为负的值（含增减量和覆盖读数），输入为非负整数。金额以最小单位表示，可能超过 2 的 53 次方。所有万分比均在 0 到 10000 之间。

- quantity 用量有增减和覆盖两种操作。replace 为真时直接取 delta，否则先和 used 相加。再将结果限制在 0 到 ceiling 之间。旧用量可能高于上限，ceiling 为 None 才表示无上限。
- rent 总用量的前 free 单位免费，之后至多 width 个单位按 low 计费，剩余单位按 high 计费。
- rebate 返回从新总费用中减去的优惠额。按万分之 bps 向下取整，再以 limit 封顶。None 表示无上限，0 表示无优惠。
- allow 以新总费用扣优惠后减原已收 billed 得到 movement。正额补扣需要未冻结且钱包余额足够。负额退回和零额均可通过。返回布尔值。拒绝时整笔保持原状，轨迹末列记 None。

## 公开修复样例

```text
quantity(3, 4, False, 6) -> 6
quantity(7, 3, True, 8) -> 3
rent(8, 2, 3, 2, 4) -> 18
rebate(150, 1500, 40) -> 22
allow(2, 4, False) -> True
allow(1, 2, True) -> False
invoice((0, 0, 50, 2, 3, 2, 4, 9), (8, False, 1500, 40, False)) -> ((8, 16, 34, 16),)
```

每个修复字段填一行 Python 表达式字符串，省略 return 和注释。每条限 500 个 ASCII 字符、120 个 AST 节点。仅可使用该函数形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式以及至少两个位置参数的 min、max。布尔值和整数必须严格区分。

```json
{"answer":{"before":[],"quantity":"","rent":"","rebate":"","allow":""},"ready":false}
```
