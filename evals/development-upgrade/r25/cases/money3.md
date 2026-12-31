# 样品装箱的累计上限

修复装箱结算。状态为已装满箱数 boxes 和累计散件数 carry。事件依次为新件数 pieces、正整数容量 size、总满箱数上限 cap 和是否丢弃余件 discard。容量在同一输入中不变，初始散件少于一箱。cap 为 None 时不限，事件之间可变化。

新旧散件合并，尽量装满，q 为本次新增满箱数。若满箱总数将超限，q 改为 None，两个字段均不变，不丢弃散件。否则累加满箱数，若 discard 为真则余件清零，反之保留余件。即使未满一箱也适用。

## 旧代码与调用约定

```python
def decide(boxes, carry, pieces, size, cap, discard):
    return pieces//size

def left(boxes, carry, pieces, size, cap, discard, q):
    return boxes+q if q is not None else boxes

def right(boxes, carry, pieces, size, cap, discard, q):
    return 0 if discard else pieces%size
```

除明确说明外，数值是非负整数，标志为布尔值。输入第一项是 (boxes, carry) 初始状态，其余各项为事件。
将当前状态与事件展开传给 decide 得到 q。left 和 right 都用同一份更新前的参数，末尾追加 q。
它们的返回值依次组成新状态。每次记录 [q, 新 boxes, 新 carry]，包括忽略或拒绝的事件。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((2, 2), (2, 3, 3, False), (1, 3, 2, True))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((1, 1), (3, 3, 2, False), (2, 3, 4, True))
-> ((1, 2, 1), (1, 3, 0))
```
