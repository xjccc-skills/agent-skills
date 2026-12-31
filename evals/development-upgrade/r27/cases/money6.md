# 金额归集中的抵扣顺序

debt 为待抵扣金额，saved 为已归集金额。若 sweep 为假，整笔跳过且 q 为 None。
否则先用 amount 尽量抵扣 debt，再把余款尽量存入 saved。limit 为 None 时全部余款可存，否则本次存入量不得超过剩余容量。已有存款不低于 limit 时容量为零，无需转出。
q 为实际存入量，未存入的余款退回。

未指定更新的字段保持原值。除明确说明外，数值均为非负整数，标志为布尔值。合法状态与输入的绝对值小于 2 的 128 次方，使用精确整数计算。

## 旧代码与调用约定

```python
def decide(debt, saved, amount, limit, sweep):
    return min(amount,limit or amount) if sweep else None

def left(debt, saved, amount, limit, sweep, q):
    return max(0,debt-amount) if q is not None else debt

def right(debt, saved, amount, limit, sweep, q):
    return saved+q if q is not None else saved
```

首项是初态 (debt, saved)，后续每项是一个事件。将当前状态和事件按形参顺序展开传给 decide 得 q。left 和 right 均使用这份更新前参数并追加 q，返回值组成下一状态。每步记录 [q, 新 debt, 新 saved]。

```text
((8, 3), (3, 5, True), (6, 0, True), (2, None, False), (5, 7, True))
```

answer 仅含 before、after、edits。before 和 after 是上面同一输入分别从同一初态出发的完整记录数组。before 严格运行旧代码，旧状态即使违反规格也继续传递，after 按正确规格运行。None 写为 null，严格区分布尔和整数。

edits 为对象，仅列出错误函数名及其修复后的单行 Python 返回表达式字符串。用规格指定的 q 独立判断 left 和 right，省略正确函数。
每个表达式最多 500 个 ASCII 字符、120 个 AST 节点（含表达式根节点、运算符与名称上下文），无 return、换行、注释和赋值。
只允许本函数形参、整数、True、False、None、括号、+ - * // %、== != < <= > >=、is None、is not None、and or not、条件表达式和至少两个位置参数的 min、max。禁止其他身份比较。

## 公开检查

核对 before 和修复后下列独立样例的完整记录。所有合法输入都须满足规格。

```text
((2, 1), (4, 2, True), (2, None, True), (1, 0, True))
-> ((1, 0, 2), (2, 0, 4), (0, 0, 4))
```
