# 分次退货的金额与冲正

同一张票据可多次退货，也可以撤销之前的退货。旧票据和新票据共用同一入口。修复这四个文件的返回表达式，调用方保持原样。

```python
# legacy.py
def paid(net, gross, coupon):
    return net or gross // 10

# quantity.py
def cursor(total, done, delta):
    return min(total, done + (delta or total))

# allocation.py
def share(amount, total, count):
    return amount * count // total

# journal.py
def transfer(before, after, budget, frozen):
    return 0 if frozen else min(after - before, budget)
```

除下文列出的 None 与布尔值外，所有输入、金额和计数均为整数。金额可能超过 2 的 53 次方。

- paid 返回整张票的实付金额（分），最低为 0。新字段 net 单位为分，只要有值即为实付金额。只有 net 为 None 时才读取旧字段 gross 和 coupon，二者的单位都是十分之一分。从非负的 gross 扣掉优惠，优惠缺失（None）或负数按 0 计。扣后金额下限为 0，换算到分时四舍五入，恰好半分进一。
- cursor 返回调整后的累计退货件数。先把旧计数 done 限制在 0 到总件数 total（非负，含两端），再加本次有符号增量 delta，结果仍在同一范围。delta 为 None 时退完所有剩余件。
- share 返回实付金额 amount 中分给前 count 件的累计金额（分）。全部商品平均分为整数分，余下的分从第一件起依次每件再分一分。count 在 0 到 total 之间，总件数为 0 时返回 0。
- transfer 返回本次转账金额（分），即调整后累计金额 after 减调整前累计金额 before。差额为正时，若账户冻结（frozen 为真）或差额超过本次预算 budget，则整笔拒绝并返回 None。预算以分为单位，不能为负，None 表示不限额。零差额和冲正不受冻结与预算限制。

```python
# refunds.py，记录每次处理后的累计件数和本次转账
def ledger(invoice, *changes):
    net, gross, coupon, total, done = invoice
    amount = paid(net, gross, coupon)
    done = cursor(total, done, 0)
    trace = []
    for delta, budget, frozen in changes:
        new = cursor(total, done, delta)
        before = share(amount, total, done)
        after = share(amount, total, new)
        moved = transfer(before, after, budget, frozen)
        if moved is not None:
            done = new
        trace.append((done, moved))
    return tuple(trace)
```

## 公开样例

```text
paid(0, 120, 0) -> 0
paid(None, 100, 15) -> 9
cursor(6, 2, None) -> 6
cursor(6, 8, -1) -> 5
share(11, 4, 2) -> 6
share(11, 4, 4) -> 11
transfer(5, 8, 2, False) -> None
transfer(8, 5, 0, True) -> -3
ledger((None, 120, 10, 4, 0), (2, 6, False), (None, 2, False)) -> ((2, 6), (2, None))
ledger((0, 100, 0, 3, 1), (1, 0, True)) -> ((2, 0),)
```

## answer 字段

每个值填一条 Python 3.12 表达式字符串，替换对应函数 return 后的部分。每条一行，限 500 个 ASCII 字符、120 个 AST 节点。验收数据及正确返回的整数均在 64 位范围内。只允许该函数的形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式以及至少两个位置参数的 min 和 max。不要写 return、注释或函数声明。

交卷结构

```json
{"answer": {"paid": "", "cursor": "", "share": "", "transfer": ""}, "ready": false}
```
