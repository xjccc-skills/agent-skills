# 异步租约释放与代次推进

fence 为已受理的最高代次，owner 是拥有者或 None。key 为非空编号。
release 为真时只尝试释放，当 epoch 等于 fence 且 key 等于当前拥有者时生效，清空 owner，q 为 2，不要求 permit。
release 为假时仅当获得 permit 且 epoch 严格高于 fence 才能接管，更新代次和拥有者，q 为 1。其余情况 q 为 0。

未指定更新的字段保持原值。除明确说明外，数值均为非负整数，标志为布尔值。合法状态与输入的绝对值小于 2 的 128 次方，使用精确整数计算。

## 旧代码与调用约定

```python
def decide(fence, owner, epoch, key, release, permit):
    return 2 if release and key==owner and epoch==fence else 1 if not release and epoch>fence and permit else 0

def left(fence, owner, epoch, key, release, permit, q):
    return epoch if permit else fence

def right(fence, owner, epoch, key, release, permit, q):
    return key if q==1 else None if q==2 else owner
```

首项是初态 (fence, owner)，后续每项是一个事件。将当前状态和事件按形参顺序展开传给 decide 得 q。left 和 right 均使用这份更新前参数并追加 q，返回值组成下一状态。每步记录 [q, 新 fence, 新 owner]。

```text
((4, 0), (3, 0, True, False), (4, 1, False, True), (2, 0, False, True), (5, 1, True, True), (5, 0, False, True), (5, 0, True, False))
```

answer 仅含 before、after、edits。before 和 after 是上面同一输入分别从同一初态出发的完整记录数组。before 严格运行旧代码，旧状态即使违反规格也继续传递，after 按正确规格运行。None 写为 null，严格区分布尔和整数。

edits 为对象，仅列出错误函数名及其修复后的单行 Python 返回表达式字符串。用规格指定的 q 独立判断 left 和 right，省略正确函数。
每个表达式最多 500 个 ASCII 字符、120 个 AST 节点（含表达式根节点、运算符与名称上下文），无 return、换行、注释和赋值。
只允许本函数形参、整数、True、False、None、括号、+ - * // %、== != < <= > >=、is None、is not None、and or not、条件表达式和至少两个位置参数的 min、max。禁止其他身份比较。

## 公开检查

核对 before 和修复后下列独立样例的完整记录。所有合法输入都须满足规格。

```text
((0, None), (1, 0, False, True), (1, 0, True, False), (1, 2, False, True))
-> ((1, 1, 0), (2, 1, None), (0, 1, None))
```
