# 一次订购分段提货

同一订单总价为 price 分，共 total 件。total 为固定正整数，price 固定且非负。当前已提取 picked 件，介于 0 和 total 之间。本次申请 take 件，愿支付至多 budget 分。take 和 budget 均为非负整数。

- quote 返回本次应付分数。提走 k 件后的累计应付金额为总价乘以 k 再除以总件数，向上取整。本次应付取两个累计值之差。超出剩余件数的部分自动取消。此步忽略预算。
- post 仅当报价 q 不超过预算时完成本次可提取部分，更新已提件数，否则整笔不提。即使本次应付为零也要按约定提取。不得超过 total。

## 旧代码和不可改的调用规则

```python
def quote(picked, total, price, take, budget):
    return price*take//total

def post(picked, total, price, take, budget, q):
    return min(total,picked+take) if q <= budget else picked
```

输入的第一项是初始 picked，其余各项为事件元组。每次用当前状态与本条事件依次展开调用 quote，再用同样参数并在末尾追加刚才的返回值调用 post。用 post 返回值更新状态。每次都记录 [quote 返回值, post 返回值]，包括未接受的事件。
除明确标注的布尔值和 None 外，数值均为整数。

## 交卷

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整输出数组，保留旧行为。
Python 元组写成 JSON 数组，None 写 null，布尔值与整数严格区分。

```text
(0, (4, 6, 1, 1), (4, 6, 1, 1), (4, 6, 4, 4))
```

edits 是对象，只为有错的函数填写函数名及修复后的一行 Python 返回表达式字符串，不改变接口。
正确函数必须省略。若全都正确，提交空对象。每条表达式至多 500 个 ASCII 字符、120 个 AST 节点。
不用 return、注释或赋值。只允许本函数形参、整数、True、False、None、括号、
`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、`and or not`、条件表达式和至少两个位置参数的 min、max。
不得使用 is True 等其他身份比较。

## 公开检查

核对 before 以及修复后下列样例的完整输出。所有合法输入均需满足规范。

```text
(0, (3, 7, 1, 3), (3, 7, 2, 4))
-> ((3, 1), (4, 3))
```
