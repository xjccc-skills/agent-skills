# 金额兑换的手续费与试算

points 为可用点数，credits 为已兑金额。本次最多兑换 amount 个单位，每单位花费 unit 个点（unit 为正整数），整笔另收一次 fee。
q 为扣费后最多能兑的单位数，受本次请求上限约束。不能兑换至少一个单位时返回 None。
仅当 confirmed 为真且能兑换时，扣除对应点数和手续费，并增加已兑金额。

未指定更新的字段保持原值。除明确说明外，数值均为非负整数，标志为布尔值。合法状态与输入的绝对值小于 2 的 128 次方，使用精确整数计算。

## 旧代码与调用约定

```python
def decide(points, credits, amount, unit, fee, confirmed):
    return min(amount,(points-fee)//unit) if amount and points-fee>=unit else None

def left(points, credits, amount, unit, fee, confirmed, q):
    return points-q*unit-fee if q is not None else points

def right(points, credits, amount, unit, fee, confirmed, q):
    return credits+q if q is not None else credits
```

首项是初态 (points, credits)，后续每项是一个事件。将当前状态和事件按形参顺序展开传给 decide 得 q。left 和 right 均使用这份更新前参数并追加 q，返回值组成下一状态。每步记录 [q, 新 points, 新 credits]。

```text
((17, 2), (4, 4, 2, False), (0, 3, 1, True), (2, 5, 1, True), (1, 2, 2, True))
```

answer 仅含 before、after、edits。before 和 after 是上面同一输入分别从同一初态出发的完整记录数组。before 严格运行旧代码，旧状态即使违反规格也继续传递，after 按正确规格运行。None 写为 null，严格区分布尔和整数。

edits 为对象，仅列出错误函数名及其修复后的单行 Python 返回表达式字符串。用规格指定的 q 独立判断 left 和 right，省略正确函数。
每个表达式最多 500 个 ASCII 字符、120 个 AST 节点（含表达式根节点、运算符与名称上下文），无 return、换行、注释和赋值。
只允许本函数形参、整数、True、False、None、括号、+ - * // %、== != < <= > >=、is None、is not None、and or not、条件表达式和至少两个位置参数的 min、max。禁止其他身份比较。

## 公开检查

核对 before 和修复后下列独立样例的完整记录。所有合法输入都须满足规格。

```text
((10, 1), (4, 3, 2, False), (3, 3, 2, True), (1, 2, 0, True))
-> ((2, 10, 1), (2, 2, 3), (1, 0, 4))
```
