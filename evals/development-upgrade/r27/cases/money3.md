# 金额按序均摊与撤销

pot 是剩余金额，parts 是剩余份数。仅当 take 介于 1 和 parts 之间（含端点）时才能领取，否则 q 为 None。
将 pot 平分为 parts 个整数份，余款按顺序从第一份起每份多一，直到分完。q 是前 take 份的合计。
若本次领取有效且 cancel 为假，扣减已领金额和份数。空余额和零份数都可能作为初态。

未指定更新的字段保持原值。除明确说明外，数值均为非负整数，标志为布尔值。合法状态与输入的绝对值小于 2 的 128 次方，使用精确整数计算。

## 旧代码与调用约定

```python
def decide(pot, parts, take, cancel):
    return pot*take//parts if parts else None

def left(pot, parts, take, cancel, q):
    return pot-q if q and not cancel else pot

def right(pot, parts, take, cancel, q):
    return parts-take if not cancel and q else parts
```

首项是初态 (pot, parts)，后续每项是一个事件。将当前状态和事件按形参顺序展开传给 decide 得 q。left 和 right 均使用这份更新前参数并追加 q，返回值组成下一状态。每步记录 [q, 新 pot, 新 parts]。

```text
((10, 6), (2, False), (2, True), (3, False), (2, False))
```

answer 仅含 before、after、edits。before 和 after 是上面同一输入分别从同一初态出发的完整记录数组。before 严格运行旧代码，旧状态即使违反规格也继续传递，after 按正确规格运行。None 写为 null，严格区分布尔和整数。

edits 为对象，仅列出错误函数名及其修复后的单行 Python 返回表达式字符串。用规格指定的 q 独立判断 left 和 right，省略正确函数。
每个表达式最多 500 个 ASCII 字符、120 个 AST 节点（含表达式根节点、运算符与名称上下文），无 return、换行、注释和赋值。
只允许本函数形参、整数、True、False、None、括号、+ - * // %、== != < <= > >=、is None、is not None、and or not、条件表达式和至少两个位置参数的 min、max。禁止其他身份比较。

## 公开检查

核对 before 和修复后下列独立样例的完整记录。所有合法输入都须满足规格。

```text
((2, 5), (2, False), (1, False), (3, False))
-> ((2, 0, 3), (0, 0, 2), (None, 0, 2))
```
