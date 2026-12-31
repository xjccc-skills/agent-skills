# 储值账户的转存手续费

修复金额转存。状态为可用余额 cash 和已转入本金 vault，单位均为分。事件依次为本金 debit、整数百分比费率 rate、累计本金上限 cap、是否结算 settled。手续费为本金乘费率除以 100 向上取整。

q 为本金加手续费。若 q 超过余额或转入后本金总额超过上限，q 改为 None。报价时不看 settled。仅报价有效且已结算时同时从余额扣除 q 并向本金加 debit，其他情况下两个字段都保持不变。每次事件使用当次上限，None 表示不限。

## 旧代码与调用约定

```python
def decide(cash, vault, debit, rate, cap, settled):
    return debit + debit*rate//100

def left(cash, vault, debit, rate, cap, settled, q):
    return cash-q if q is not None else cash

def right(cash, vault, debit, rate, cap, settled, q):
    return vault+debit if q is not None and settled else vault
```

除明确说明外，数值是非负整数，标志为布尔值。输入第一项是 (cash, vault) 初始状态，其余各项为事件。
将当前状态与事件展开传给 decide 得到 q。left 和 right 都用同一份更新前的参数，末尾追加 q。
它们的返回值依次组成新状态。每次记录 [q, 新 cash, 新 vault]，包括忽略或拒绝的事件。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((9, 2), (3, 25, 5, False), (4, 26, 5, True))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((8, 0), (4, 25, 4, True), (4, 0, 8, True))
-> ((5, 3, 4), (None, 3, 4))
```
