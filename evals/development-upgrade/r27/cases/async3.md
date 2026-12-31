# 异步副本的首次多数通知

epoch 为当前轮次，mask 为 0 至 7 的整数，二进制三位记录已确认的副本。每次 bit 只可能是 1、2、4 之一。
忽略 valid 为假、version 小于 epoch 或本轮同一副本重复确认的事件，q 为 0。更高轮次的有效确认先将轮次更新为 version，清空旧确认，再按新轮次处理。
每次受理都登记该副本。若本轮已确认数由一个变为两个，q 为 2，其余受理 q 为 1。

未指定更新的字段保持原值。除明确说明外，数值均为非负整数，标志为布尔值。合法状态与输入的绝对值小于 2 的 128 次方，使用精确整数计算。

## 旧代码与调用约定

```python
def decide(epoch, mask, version, bit, valid):
    return 1 if valid and version>=epoch else 0

def left(epoch, mask, version, bit, valid, q):
    return max(version,epoch)

def right(epoch, mask, version, bit, valid, q):
    return mask+bit if q else mask
```

首项是初态 (epoch, mask)，后续每项是一个事件。将当前状态和事件按形参顺序展开传给 decide 得 q。left 和 right 均使用这份更新前参数并追加 q，返回值组成下一状态。每步记录 [q, 新 epoch, 新 mask]。

```text
((2, 1), (2, 1, True), (2, 2, True), (3, 1, True), (2, 4, True), (3, 4, True))
```

answer 仅含 before、after、edits。before 和 after 是上面同一输入分别从同一初态出发的完整记录数组。before 严格运行旧代码，旧状态即使违反规格也继续传递，after 按正确规格运行。None 写为 null，严格区分布尔和整数。

edits 为对象，仅列出错误函数名及其修复后的单行 Python 返回表达式字符串。用规格指定的 q 独立判断 left 和 right，省略正确函数。
每个表达式最多 500 个 ASCII 字符、120 个 AST 节点（含表达式根节点、运算符与名称上下文），无 return、换行、注释和赋值。
只允许本函数形参、整数、True、False、None、括号、+ - * // %、== != < <= > >=、is None、is not None、and or not、条件表达式和至少两个位置参数的 min、max。禁止其他身份比较。

## 公开检查

核对 before 和修复后下列独立样例的完整记录。所有合法输入都须满足规格。

```text
((1, 0), (1, 1, True), (1, 4, True), (1, 2, True), (2, 4, False))
-> ((1, 1, 1), (2, 1, 5), (1, 1, 7), (0, 1, 7))
```
