# 金额换算中的负余数

total 是当前整额，carry 为累计细额，取值为 -10 至 9。每次把 value 计入 carry，reverse 为真时改为扣减。
按 20 细额兑 1 整额，将变更后的细额折算为最近的有符号整数，恰好一半时取较大者。
若 total 加该整数后为负或超过 limit，q 为 None 并拒绝本次变更。limit 为 None 表示不限。
否则 q 为该整数，整额增加 q，变更后的细额扣除本次已折算部分后作为新的 carry。

未指定更新的字段保持原值。除明确说明外，数值均为非负整数，标志为布尔值。合法状态与输入的绝对值小于 2 的 128 次方，使用精确整数计算。

## 旧代码与调用约定

```python
def decide(total, carry, value, limit, reverse):
    return (carry+value)//20

def left(total, carry, value, limit, reverse, q):
    return total+q if q is not None else total

def right(total, carry, value, limit, reverse, q):
    return (carry+value)%20
```

首项是初态 (total, carry)，后续每项是一个事件。将当前状态和事件按形参顺序展开传给 decide 得 q。left 和 right 均使用这份更新前参数并追加 q，返回值组成下一状态。每步记录 [q, 新 total, 新 carry]。

```text
((2, -9), (19, 2, False), (20, None, True), (50, 8, True), (4, 1, False))
```

answer 仅含 before、after、edits。before 和 after 是上面同一输入分别从同一初态出发的完整记录数组。before 严格运行旧代码，旧状态即使违反规格也继续传递，after 按正确规格运行。None 写为 null，严格区分布尔和整数。

edits 为对象，仅列出错误函数名及其修复后的单行 Python 返回表达式字符串。用规格指定的 q 独立判断 left 和 right，省略正确函数。
每个表达式最多 500 个 ASCII 字符、120 个 AST 节点（含表达式根节点、运算符与名称上下文），无 return、换行、注释和赋值。
只允许本函数形参、整数、True、False、None、括号、+ - * // %、== != < <= > >=、is None、is not None、and or not、条件表达式和至少两个位置参数的 min、max。禁止其他身份比较。

## 公开检查

核对 before 和修复后下列独立样例的完整记录。所有合法输入都须满足规格。

```text
((1, 0), (10, 1, False), (10, None, True), (11, None, True))
-> ((None, 1, 0), (0, 1, -10), (-1, 0, -1))
```
