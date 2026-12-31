# 票款抵用余额的混合支付

balance 是现有抵用分数。每张票标价 price 分，至少需支付现金 cash 分。每使用完整 block 个抵用分可以抵去 value 分票款，不允许拆块或找零。单张票可使用的抵用分数上限 limit 为非负整数或 None（不限）。block 与 value 为正整数，其余数值非负。

- quote 给出本次可以使用的最多抵用**分数**，不要返回抵扣金额或块数。标价低于最低现金要求时不能抵用。
- post 根据报价 q 扣除抵用分数。只有本次票据被核销（布尔参数 settled 为真）时才扣除，否则余额原样保留。下一张票可使用不同的兑换条件。

## 旧代码和不可改的调用规则

```python
def quote(balance, price, cash, block, value, limit, settled):
    return min(balance,limit or balance,price//value*block)

def post(balance, price, cash, block, value, limit, settled, q):
    return balance-q
```

输入的第一项是初始 balance，其余各项为事件元组。每次用当前状态与本条事件依次展开调用 quote，再用同样参数并在末尾追加刚才的返回值调用 post。用 post 返回值更新状态。每次都记录 [quote 返回值, post 返回值]，包括未接受的事件。
除明确标注的布尔值和 None 外，数值均为整数。

## 交卷

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整输出数组，保留旧行为。
Python 元组写成 JSON 数组，None 写 null，布尔值与整数严格区分。

```text
(8, (7, 2, 3, 4, 0, False), (6, 0, 2, 2, 3, False), (4, 2, 3, 2, None, True))
```

edits 是对象，只为有错的函数填写函数名及修复后的一行 Python 返回表达式字符串，不改变接口。
正确函数必须省略。若全都正确，提交空对象。每条表达式至多 500 个 ASCII 字符、120 个 AST 节点。
不用 return、注释或赋值。只允许本函数形参、整数、True、False、None、括号、
`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、`and or not`、条件表达式和至少两个位置参数的 min、max。
不得使用 is True 等其他身份比较。

## 公开检查

核对 before 以及修复后下列样例的完整输出。所有合法输入均需满足规范。

```text
(6, (5, 1, 2, 2, 5, True), (3, 4, 2, 2, 2, True))
-> ((4, 2), (0, 2))
```
