# 月累计返利的红字调整

修复金额冲销。状态为本月净额 net 和已占用的活动预算 used，均以分计。事件依次为本次有符号整数增量 delta、整数百分比费率 rate（0 到 100）、当次预算上限 maximum（None 表示不限）。

按当次费率分别计算新旧净额对应的返利，每次乘费率除以 100 后四舍五入到整分，恰好半分向上。q 是新返利减旧返利。若新净额为负，或 used 加 q 后小于零或超上限，拒绝并返回 q 为 None，两个字段都不变。否则两个字段分别加 delta 和 q。已有 used 可与旧返利不同，q 为零也须办理有效调整。

## 旧代码与调用约定

```python
def decide(net, used, delta, rate, maximum):
    return delta*rate//100

def left(net, used, delta, rate, maximum, q):
    return net+delta if q else net

def right(net, used, delta, rate, maximum, q):
    return used+q if q is not None else used
```

除明确说明外，数值是非负整数，标志为布尔值。输入第一项是 (net, used) 初始状态，其余各项为事件。
将当前状态与事件展开传给 decide 得到 q。left 和 right 都用同一份更新前的参数，末尾追加 q。
它们的返回值依次组成新状态。每次记录 [q, 新 net, 新 used]，包括忽略或拒绝的事件。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((3, 2), (-1, 50, 4), (2, 50, 2))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((0, 0), (4, 50, 2), (-2, 50, 2))
-> ((2, 4, 2), (-1, 2, 1))
```
