# 异步区间复制的强制替换

现有连续区间为左闭右开 [start,stop)，start 严格小于 stop。消息从 offset 开始，宽度为 width。
若 trusted 为假或宽度为零，q 为 0。否则 forced 为真时无条件用新区间整体替换旧区间，q 为 3。
其余消息若与旧区间之间有正长度间隙，q 为 0。若完全包含于旧区间，q 为 1。其他相交或紧邻情形下取两区间的并集作为新状态，q 为 2。

未指定更新的字段保持原值。除明确说明外，数值均为非负整数，标志为布尔值。合法状态与输入的绝对值小于 2 的 128 次方，使用精确整数计算。

## 旧代码与调用约定

```python
def decide(start, stop, offset, width, trusted, forced):
    return 3 if forced else 2 if offset<=stop else 0

def left(start, stop, offset, width, trusted, forced, q):
    return offset if q==3 else min(start,offset) if q==2 else start

def right(start, stop, offset, width, trusted, forced, q):
    return max(stop,offset+width) if q else stop
```

首项是初态 (start, stop)，后续每项是一个事件。将当前状态和事件按形参顺序展开传给 decide 得 q。left 和 right 均使用这份更新前参数并追加 q，返回值组成下一状态。每步记录 [q, 新 start, 新 stop]。

```text
((3, 7), (4, 1, True, False), (0, 1, False, True), (3, 0, True, True), (7, 4, True, False))
```

answer 仅含 before、after、edits。before 和 after 是上面同一输入分别从同一初态出发的完整记录数组。before 严格运行旧代码，旧状态即使违反规格也继续传递，after 按正确规格运行。None 写为 null，严格区分布尔和整数。

edits 为对象，仅列出错误函数名及其修复后的单行 Python 返回表达式字符串。用规格指定的 q 独立判断 left 和 right，省略正确函数。
每个表达式最多 500 个 ASCII 字符、120 个 AST 节点（含表达式根节点、运算符与名称上下文），无 return、换行、注释和赋值。
只允许本函数形参、整数、True、False、None、括号、+ - * // %、== != < <= > >=、is None、is not None、and or not、条件表达式和至少两个位置参数的 min、max。禁止其他身份比较。

## 公开检查

核对 before 和修复后下列独立样例的完整记录。所有合法输入都须满足规格。

```text
((3, 5), (0, 3, True, False), (1, 1, True, False), (2, 2, True, True))
-> ((2, 0, 5), (1, 0, 5), (3, 2, 4))
```
