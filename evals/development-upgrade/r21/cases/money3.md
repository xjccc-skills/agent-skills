# 优惠券和授信额度

修复以下四个文件中各自的返回表达式，保留调用方和函数签名。

```python
# expiry.py
def valid(stock, expiry, now):
    return stock if not expiry or now <= expiry else 0

# coupon.py
def offer(price, stock, rate, cash_min):
    return min(stock, (price * rate + 500) // 1000)

# charge.py
def payment(price, discount, cash, credit, locked):
    return price - discount if not locked and cash >= price else None

# cashback.py
def rebate(paid, rate, limit):
    return min(limit, paid * rate // 1000)
```

顺序处理同一钱包的订单。金额单位为分，可能超过 2 的 53 次方。每笔先清理过期券，再尝试一次性付款，最后将返现记入现金。付款失败不消耗优惠券，已过期的券仍要清掉。

- valid 返回尚可用的券额 stock，最低为 0。到达或超过失效时间 expiry 即清零。expiry 为 None 表示长期有效，时间戳从 0 开始。
- offer 返回对非负原价 price 使用的最大优惠。不能超过可用券额 stock，也不能超过原价的千分之 rate 向下取整。现金应付额至少为 cash_min，负下限视为 0。原价已低于下限时优惠为 0。
- payment 返回扣除优惠 discount 后的现金实付额，不足以支付或现金锁定（locked 为真）时返回 None。现金余额 cash 可低至负的授信额度 credit，额度非负。实付额为 0 时无需动用现金，即使锁定也可成交。
- rebate 返回返现金额。失败订单 paid 为 None，返现为 0。成功按现金实付额的千分之 rate 四舍五入到整分，恰好半分向上进一。返现不得超过非负限额 limit，None 表示不限额。优惠比例与返现比例各自在 0 到 1000 之间。

```python
# service.py
def checkout(wallet, *orders):
    cash, credit, stock, expiry = wallet
    trace = []
    for now, price, rate, cash_min, locked, bonus_rate, limit in orders:
        stock = valid(stock, expiry, now)
        discount = offer(price, stock, rate, cash_min)
        paid = payment(price, discount, cash, credit, locked)
        bonus = rebate(paid, bonus_rate, limit)
        if paid is not None:
            cash -= paid
            stock -= discount
        cash += bonus
        trace.append((cash, stock, paid))
    return tuple(trace)
```

## 公开样例

```text
valid(8, 9, 8) -> 8
valid(8, 9, 9) -> 0
offer(11, 10, 500, 1) -> 5
offer(10, 10, 900, 3) -> 7
payment(9, 2, 5, 1, False) -> None
payment(9, 3, 5, 1, False) -> 6
rebate(6, 250, None) -> 2
rebate(6, 500, 2) -> 2
checkout((5, 1, 4, 10), (1, 12, 1000, 0, False, 500, None), (2, 10, 1000, 0, False, 500, None)) -> ((5, 4, None), (2, 0, 6))
```

每个字段填一条 Python 3.12 表达式字符串，每条一行，限 500 个 ASCII 字符、120 个 AST 节点。只允许本函数的形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式和至少两个位置参数的 min、max。省略 return，不写注释。除明确标出的布尔值和 None，输入和正确返回均为 64 位范围内的整数，类型必须一致。

```json
{"answer":{"valid":"","offer":"","payment":"","rebate":""},"ready":false}
```
