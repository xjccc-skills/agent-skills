# 跨币种冲正与尾差

推演下列 Python 3.12 程序并只替换四个模块各自的返回表达式，保持接口和调用方不变。各事件按到达顺序执行。

```python
# principal.py
def principal(gross, fee, refund):
    return fee - gross if refund else gross - fee

# whole.py
def whole(amount, rate, scale, tail):
    return amount * rate // scale

# residue.py
def residue(amount, rate, scale, tail, posted):
    return (amount * rate + tail) % scale

# protect.py
def protect(total, locked, posted, target):
    return min(target, max(0, locked + posted))

# service.py
def exchange(account, *events):
    total, locked, tail, scale = account
    trace = []
    for gross, fee, refund, rate, target in events:
        amount = principal(gross, fee, refund)
        posted = whole(amount, rate, scale, tail)
        tail = residue(amount, rate, scale, tail, posted)
        locked = protect(total, locked, posted, target)
        total += posted
        trace.append((total, locked, tail, posted))
    return tuple(trace)
```

## 旧代码诊断

before 填下列调用的原始实际返回值。每一步输出四列，元组用 JSON 数组表示，None 写 null。保留原程序的错误。

```python
exchange((4, 3, 1, 10), (3, 1, True, 4, 2), (8, 1, False, 3, 1), (0, 2, True, 5, 0))
```

## 修复要求

除布尔开关、None 和明确允许为负的值（含总额、退款冲正和换算尾差），输入为非负整数。金额以最小单位表示，可能超过 2 的 53 次方。汇率分子 rate 为非负整数。

- principal gross 以原币最小单位计。gross 为 0 时不收手续费，返回 0。正常入款扣原币手续费 fee 后最低为 0，退款时退 gross 并另扣 fee，故返回两者之和的相反数。
- whole 按 rate / scale 换算。分子为 amount × rate 加上一笔有符号尾差 tail，除以正整数 scale 后向零截断，返回入账数 posted。初始尾差绝对值小于 scale。
- residue 保留实际分子减去已入账数与 scale 的乘积。退款时尾差可以为负，同一账户始终使用相同 scale。
- protect total 为旧总额，可为负。旧保留金 locked 不超过旧总额正部。正入账时将全部增量加到旧保留金后受新上限 target 限制。零或负入账不应用新上限也不直接调减旧保留金。最后所有情况均要将新保留金限制在 0 到新总额正部之间。

## 公开修复样例

```text
principal(11, 2, False) -> 9
principal(12, 3, True) -> -15
whole(6, 3, 10, 4) -> 2
residue(6, 3, 10, 4, 2) -> 2
protect(7, 3, 5, 6) -> 6
exchange((7, 3, 4, 10), (8, 2, False, 3, 6)) -> ((9, 5, 2, 2),)
```

每个修复字段填一行 Python 表达式字符串，省略 return 和注释。每条限 500 个 ASCII 字符、120 个 AST 节点。仅可使用该函数形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式以及至少两个位置参数的 min、max。布尔值和整数必须严格区分。

```json
{"answer":{"before":[],"principal":"","whole":"","residue":"","protect":""},"ready":false}
```
