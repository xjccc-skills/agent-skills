# 异步重试的唤醒与递增间隔

count 为连续失败次数，due 为下次最早允许时间或 None。只有 wake 为真才可能尝试，并要求 due 为 None 或 now 不早于 due。未尝试时 q 为 0。
尝试且 success 为真时 q 为 2，清零计数，due 置 None。尝试失败时 q 为 1，失败次数加一。新间隔等于从 1 到新失败次数的整数之和，超过 ceiling 则取 ceiling，新 due 为 now 加该间隔。
不要假定事件时间单调或用时间反推初始次数。

未指定更新的字段保持原值。除明确说明外，数值均为非负整数，标志为布尔值。合法状态与输入的绝对值小于 2 的 128 次方，使用精确整数计算。

## 旧代码与调用约定

```python
def decide(count, due, now, success, ceiling, wake):
    return 2 if success else 1 if wake and (not due or now>due) else 0

def left(count, due, now, success, ceiling, wake, q):
    return count+1 if q==1 else 0 if q==2 else count

def right(count, due, now, success, ceiling, wake, q):
    return now+min(count+1,ceiling) if q==1 else None
```

首项是初态 (count, due)，后续每项是一个事件。将当前状态和事件按形参顺序展开传给 decide 得 q。left 和 right 均使用这份更新前参数并追加 q，返回值组成下一状态。每步记录 [q, 新 count, 新 due]。

```text
((1, 3), (2, True, 4, True), (3, False, 5, False), (4, False, 4, True), (5, False, 2, True), (6, True, 1, True))
```

answer 仅含 before、after、edits。before 和 after 是上面同一输入分别从同一初态出发的完整记录数组。before 严格运行旧代码，旧状态即使违反规格也继续传递，after 按正确规格运行。None 写为 null，严格区分布尔和整数。

edits 为对象，仅列出错误函数名及其修复后的单行 Python 返回表达式字符串。用规格指定的 q 独立判断 left 和 right，省略正确函数。
每个表达式最多 500 个 ASCII 字符、120 个 AST 节点（含表达式根节点、运算符与名称上下文），无 return、换行、注释和赋值。
只允许本函数形参、整数、True、False、None、括号、+ - * // %、== != < <= > >=、is None、is not None、and or not、条件表达式和至少两个位置参数的 min、max。禁止其他身份比较。

## 公开检查

核对 before 和修复后下列独立样例的完整记录。所有合法输入都须满足规格。

```text
((0, None), (0, False, 3, True), (1, False, 2, True), (2, True, 0, True))
-> ((1, 1, 1), (1, 2, 3), (0, 2, 3))
```
