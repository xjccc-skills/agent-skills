# 逐件竞拍的余额扣款

推演下列 Python 3.12 程序并只替换四个模块各自的返回表达式，保持接口和调用方不变。各事件按到达顺序执行。

```python
# wins.py
def wins(bid, rival, reserve, early):
    return bid is not None and bid > (rival or 0)

# hammer.py
def hammer(won, bid, rival, reserve, tick):
    return rival + tick if won else None

# premium.py
def premium(price, rate, minimum):
    return 0 if price is None else price * rate // 10000

# capture.py
def capture(price, fee, balance, held):
    return price + fee if price is not None and price <= balance else None

# service.py
def lots(account, *events):
    balance, held, sales, fees = account
    trace = []
    for bid, rival, reserve, early, tick, rate, minimum in events:
        won = wins(bid, rival, reserve, early)
        price = hammer(won, bid, rival, reserve, tick)
        fee = premium(price, rate, minimum)
        paid = capture(price, fee, balance, held)
        if paid is not None:
            balance -= paid
            sales += price
            fees += fee
        trace.append((balance, sales, fees, paid))
    return tuple(trace)
```

## 旧代码诊断

before 填下列调用的原始实际返回值。每一步输出四列，元组用 JSON 数组表示，None 写 null。保留原程序的错误。

```python
lots((26, 5, 1, 0), (12, 12, 8, True, 2, 500, 3), (11, 4, 6, False, 2, 0, 2), (4, 3, 5, True, 1, 0, 0))
```

## 修复要求

除布尔开关和 None，输入为非负整数。金额以最小单位表示，可能超过 2 的 53 次方。所有万分比均在 0 到 10000 之间。

- wins bid 是本方出价，rival 是最高对手出价，None 表示未出价。先判本方出价存在且不低于 reserve。没有对手或出价更高则胜，平局仅在 early 为真时胜。返回布尔值。
- hammer 未胜返回 None。独家胜出按底价 reserve 成交。否则以对手出价加 tick 计价，下限为底价，上限为本方出价。tick 为正。
- premium 未胜和零价成交都不收手续费。正价按万分之 rate 向上取整，并至少收 minimum。
- capture 返回包含手续费的实际总扣款。未胜或可用余额不足时返回 None，整笔不结算。held 是冻结资金，0 ≤ held ≤ balance。各件依次结算，sales 仅累计成交价，fees 仅累计手续费。

## 公开修复样例

```text
wins(13, 10, 8, False) -> True
hammer(True, 10, 7, 3, 1) -> 8
premium(250, 100, 1) -> 3
capture(15, 2, 20, 1) -> 17
lots((20, 1, 0, 0), (10, 7, 3, False, 1, 100, 1)) -> ((11, 8, 1, 9),)
```

每个修复字段填一行 Python 表达式字符串，省略 return 和注释。每条限 500 个 ASCII 字符、120 个 AST 节点。仅可使用该函数形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式以及至少两个位置参数的 min、max。布尔值和整数必须严格区分。

```json
{"answer":{"before":[],"wins":"","hammer":"","premium":"","capture":""},"ready":false}
```
