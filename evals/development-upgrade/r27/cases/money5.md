# 金额结算中的整箱运费

sent 是累计寄送件数，spent 是已付运费。count 可为负，若新件数为负则 q 为 None。
每箱至多 bundle 件（正整数），每使用一箱计 13，零件数无需箱子。按本次箱容量分别计算新旧件数所需的最少箱数，q 为由此产生的运费增量。
仅当 confirm 为真且 spent 加 q 后非负并未超过 cap 时写入新件数和新运费。cap 为 None 表示不限。拒绝写入仍给出本次试算结果。

未指定更新的字段保持原值。除明确说明外，数值均为非负整数，标志为布尔值。合法状态与输入的绝对值小于 2 的 128 次方，使用精确整数计算。

## 旧代码与调用约定

```python
def decide(sent, spent, count, bundle, cap, confirm):
    return (count+bundle-1)//bundle*13

def left(sent, spent, count, bundle, cap, confirm, q):
    return sent+count if confirm else sent

def right(sent, spent, count, bundle, cap, confirm, q):
    return spent+q if q is not None and confirm and 0<=spent+q else spent
```

首项是初态 (sent, spent)，后续每项是一个事件。将当前状态和事件按形参顺序展开传给 decide 得 q。left 和 right 均使用这份更新前参数并追加 q，返回值组成下一状态。每步记录 [q, 新 sent, 新 spent]。

```text
((5, 26), (-2, 4, 30, True), (2, 4, 26, True), (-7, 4, 0, True), (3, 2, 52, False))
```

answer 仅含 before、after、edits。before 和 after 是上面同一输入分别从同一初态出发的完整记录数组。before 严格运行旧代码，旧状态即使违反规格也继续传递，after 按正确规格运行。None 写为 null，严格区分布尔和整数。

edits 为对象，仅列出错误函数名及其修复后的单行 Python 返回表达式字符串。用规格指定的 q 独立判断 left 和 right，省略正确函数。
每个表达式最多 500 个 ASCII 字符、120 个 AST 节点（含表达式根节点、运算符与名称上下文），无 return、换行、注释和赋值。
只允许本函数形参、整数、True、False、None、括号、+ - * // %、== != < <= > >=、is None、is not None、and or not、条件表达式和至少两个位置参数的 min、max。禁止其他身份比较。

## 公开检查

核对 before 和修复后下列独立样例的完整记录。所有合法输入都须满足规格。

```text
((3, 13), (1, 4, 13, True), (1, 4, 13, True), (-4, 4, 0, True))
-> ((0, 4, 13), (13, 4, 13), (-13, 0, 0))
```
