# 零用金与备用额度的组合支付

修复金额结算。状态为现金余额 cash 和已用备用额度 debt。每次事件为总额度上限 limit、固定手续费 fee、应付 amount、是否已支付 paid。单位均为分。先用现金，只有不足时才将差额连同一次手续费计入备用额度。

q 为需新增占用的额度，现金足够时是 0。若 debt 加 q 超过当次上限（包括原已超限），q 改为 None。报价时不看 paid。仅在报价有效且已支付时扣除实际动用的现金并增加已用额度，其他情况下两个字段均不变。

## 旧代码与调用约定

```python
def decide(cash, debt, limit, fee, amount, paid):
    return max(0,amount-cash)+fee

def left(cash, debt, limit, fee, amount, paid, q):
    return max(0,cash-amount) if paid else cash

def right(cash, debt, limit, fee, amount, paid, q):
    return debt+q if paid else debt
```

除明确说明外，数值是非负整数，标志为布尔值。输入第一项是 (cash, debt) 初始状态，其余各项为事件。
将当前状态与事件展开传给 decide 得到 q。left 和 right 都用同一份更新前的参数，末尾追加 q。
它们的返回值依次组成新状态。每次记录 [q, 新 cash, 新 debt]，包括忽略或拒绝的事件。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((3, 2), (8, 1, 3, True), (5, 1, 2, True))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((3, 0), (6, 1, 4, True), (4, 1, 2, True))
-> ((2, 0, 2), (None, 0, 2))
```
