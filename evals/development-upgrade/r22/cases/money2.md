# 跨区包裹的计费重量

推演下列 Python 3.12 程序并只替换四个模块各自的返回表达式，保持接口和调用方不变。各事件按到达顺序执行。

```python
# weigh.py
def weigh(actual, volume, divisor):
    return max(actual or 0, (volume or 0) // divisor)

# freight.py
def freight(weight, base, first, unit, step):
    return base + (weight - first) // unit * step

# fuel.py
def fuel(price, rate, extra):
    return (price + extra) * rate // 10000

# spend.py
def spend(charge, credit, floor, excluded):
    return min(credit, charge) if not excluded else 0

# service.py
def parcels(account, *events):
    credit, cash, divisor, base, first, unit, step = account
    trace = []
    for actual, volume, rate, extra, floor, excluded in events:
        weight = weigh(actual, volume, divisor)
        price = freight(weight, base, first, unit, step)
        addon = fuel(price, rate, extra)
        charge = None if price is None else price + addon
        used = spend(charge, credit, floor, excluded)
        credit -= used
        if charge is not None:
            cash += charge - used
        trace.append((weight, charge, credit, cash))
    return tuple(trace)
```

## 旧代码诊断

before 填下列调用的原始实际返回值。每一步输出四列，元组用 JSON 数组表示，None 写 null。保留原程序的错误。

```python
parcels((11, 3, 4, 7, 3, 2, 3), (1, 13, 1000, 2, 3, False), (0, None, 0, 5, 1, True), (None, 0, 0, 0, 0, False))
```

## 修复要求

除布尔开关和 None，输入为非负整数。金额以最小单位表示，可能超过 2 的 53 次方。所有万分比均在 0 到 10000 之间。

- weigh 实际重量 actual 和体积 volume 都可能缺失 None，零均有效。仅当体积存在且除数 divisor 非零时，体积除以 divisor 向上取整得到体积重。返回可用重量中的最大值，无可用重量返回 None。
- freight 重量不可用时返回 None。否则收 base，含首重 first。超过部分每 unit 单位加 step，不足一个 unit 向上计整。unit 为正。
- fuel 基础运价 price 缺失时附加额为 0。否则只对 price 按万分之 rate 计算燃油费，四舍五入到整数，恰好一半向上，最后再加偏远附加额 extra。
- spend charge 是运价和附加额之和，缺失时不计费。返回从余额 credit 抵扣的金额。excluded 为真或缺失费用时不抵扣。否则尽可能抵扣，每单至少现金支付 floor，若费用低于该值则全额付现。cash 是累计现金支出。

## 公开修复样例

```text
weigh(2, 26, 5) -> 6
freight(8, 10, 3, 2, 4) -> 22
fuel(40, 1250, 3) -> 8
spend(22, 50, 2, False) -> 20
parcels((20, 0, 5, 10, 3, 2, 4), (2, 26, 1250, 3, 2, False)) -> ((6, 23, 0, 3),)
```

每个修复字段填一行 Python 表达式字符串，省略 return 和注释。每条限 500 个 ASCII 字符、120 个 AST 节点。仅可使用该函数形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式以及至少两个位置参数的 min、max。布尔值和整数必须严格区分。

```json
{"answer":{"before":[],"weigh":"","freight":"","fuel":"","spend":""},"ready":false}
```
