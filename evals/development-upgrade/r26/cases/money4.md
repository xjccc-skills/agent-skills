# 按万分比分账时的尾差回滚

状态为已付金额 paid 与余数 reserve（0 至 9999）。事件传入有符号净额 net、万分比 rate（0 至 10000）与上限 cap。

- 将 net 乘以 rate 再加 reserve，以 10000 为除数，q 为向下取整的商，余数非负。
- 若 paid + q 非负且不超过 cap，则 paid 加 q，同时用新余数替换 reserve。None 表示无上限，0 有效。

未指定变更的字段均保持原值，即使拒绝更新也照常输出 q。除明确说明外，数值是非负整数，标志为布尔值。输入和合法状态的绝对值小于 2 的 128 次方，精确计算，禁止截断溢出。

## 旧代码与调用约定

```python
def decide(paid, reserve, net, rate, cap):
    return net*rate//10000

def left(paid, reserve, net, rate, cap, q):
    return paid+q if paid+q>=0 and (cap is None or paid+q<=cap) else paid

def right(paid, reserve, net, rate, cap, q):
    return (net*rate+reserve)%10000
```

输入第一项为初始状态 (paid, reserve)，其余各项为事件。每次按形参顺序将当前状态与事件展开传给 decide 得到 q。
left 与 right 均使用同一份更新前参数并追加 q。两者的返回值依次组成新状态。每次都记录 [q, 新 paid, 新 reserve]。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((1, 4999), (2, 2501, 1), (1, 5000, 1))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((0, 7000), (1, 3000, 1), (3, 5001, 1))
-> ((1, 1, 0), (1, 1, 0))
```
