# 金额返还的门槛与撤单

net 是累计消费，paid 是已付返还。delta 为有符号消费增量。先验证新累计消费非负，否则 q 为 None。
按本次的 floor 和 rate 分别核算变更前、后应返还额。仅超过 floor 的部分参与，按 rate 百分比折算后取最近整数，半数向上。q 是两次独立核算的新值减旧值。
paid 加 q 后若非负且不超过 cap，更新 net 和 paid，否则仍输出差额但不记账。cap 为 None 表示不限。

未指定更新的字段保持原值。除明确说明外，数值均为非负整数，标志为布尔值。合法状态与输入的绝对值小于 2 的 128 次方，使用精确整数计算。

## 旧代码与调用约定

```python
def decide(net, paid, delta, floor, rate, cap):
    return delta*rate//100

def left(net, paid, delta, floor, rate, cap, q):
    return net+delta if q else net

def right(net, paid, delta, floor, rate, cap, q):
    return paid+q if q is not None and 0<=paid+q and (cap is None or paid+q<=cap) else paid
```

首项是初态 (net, paid)，后续每项是一个事件。将当前状态和事件按形参顺序展开传给 decide 得 q。left 和 right 均使用这份更新前参数并追加 q，返回值组成下一状态。每步记录 [q, 新 net, 新 paid]。

```text
((3, 1), (2, 4, 50, 1), (-1, 4, 50, 1), (-7, 0, 25, None), (3, 4, 50, 0))
```

answer 仅含 before、after、edits。before 和 after 是上面同一输入分别从同一初态出发的完整记录数组。before 严格运行旧代码，旧状态即使违反规格也继续传递，after 按正确规格运行。None 写为 null，严格区分布尔和整数。

edits 为对象，仅列出错误函数名及其修复后的单行 Python 返回表达式字符串。用规格指定的 q 独立判断 left 和 right，省略正确函数。
每个表达式最多 500 个 ASCII 字符、120 个 AST 节点（含表达式根节点、运算符与名称上下文），无 return、换行、注释和赋值。
只允许本函数形参、整数、True、False、None、括号、+ - * // %、== != < <= > >=、is None、is not None、and or not、条件表达式和至少两个位置参数的 min、max。禁止其他身份比较。

## 公开检查

核对 before 和修复后下列独立样例的完整记录。所有合法输入都须满足规格。

```text
((2, 0), (1, 3, 50, 0), (1, 3, 50, 0), (1, 3, 50, None))
-> ((0, 3, 0), (1, 3, 0), (1, 4, 1))
```
