# 异步增量与整包覆盖

version 为现存版本，value 为当前内容或 None。仅接受 seq 严格较新的消息。若 full 为假，还要求其序号紧接当前版本。
合格消息中，remove 为真优先删除，q 为 2，内容置 None。否则若 incoming 非 None，则写入该值，q 为 1。只有删除或写入时才将 version 推进至 seq。
其余情况 q 为 0。

未指定更新的字段保持原值。除明确说明外，数值均为非负整数，标志为布尔值。合法状态与输入的绝对值小于 2 的 128 次方，使用精确整数计算。

## 旧代码与调用约定

```python
def decide(version, value, seq, incoming, remove, full):
    return 2 if remove else 1 if seq>=version else 0

def left(version, value, seq, incoming, remove, full, q):
    return seq if q else version

def right(version, value, seq, incoming, remove, full, q):
    return incoming if q==1 and incoming else value
```

首项是初态 (version, value)，后续每项是一个事件。将当前状态和事件按形参顺序展开传给 decide 得 q。left 和 right 均使用这份更新前参数并追加 q，返回值组成下一状态。每步记录 [q, 新 version, 新 value]。

```text
((3, 2), (3, 0, False, True), (7, 9, False, False), (5, None, True, False), (8, 1, False, True))
```

answer 仅含 before、after、edits。before 和 after 是上面同一输入分别从同一初态出发的完整记录数组。before 严格运行旧代码，旧状态即使违反规格也继续传递，after 按正确规格运行。None 写为 null，严格区分布尔和整数。

edits 为对象，仅列出错误函数名及其修复后的单行 Python 返回表达式字符串。用规格指定的 q 独立判断 left 和 right，省略正确函数。
每个表达式最多 500 个 ASCII 字符、120 个 AST 节点（含表达式根节点、运算符与名称上下文），无 return、换行、注释和赋值。
只允许本函数形参、整数、True、False、None、括号、+ - * // %、== != < <= > >=、is None、is not None、and or not、条件表达式和至少两个位置参数的 min、max。禁止其他身份比较。

## 公开检查

核对 before 和修复后下列独立样例的完整记录。所有合法输入都须满足规格。

```text
((1, 5), (2, 0, False, False), (4, None, True, False), (5, None, True, True))
-> ((1, 2, 0), (0, 2, 0), (2, 5, None))
```
