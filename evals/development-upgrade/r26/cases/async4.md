# 并发分片恢复的连续窗口

状态是已恢复的整数闭区间 [start, end]，start 不大于 end。异步到来的事件为分片起止编号 first、last 和重置标志 reset。

- first 大于 last 时，即使要求重置也忽略，q 为 0。
- 对有效分片，若 reset 为真，q 为 2，整个区间替换为分片。
- 其余有效分片与当前区间重叠或相邻（中间无遗漏整数）时，q 为 1，更新为二者并集，包括完全被包含的分片。否则忽略，q 为 0。

未指定变更的字段均保持原值，即使拒绝更新也照常输出 q。除明确说明外，数值是非负整数，标志为布尔值。输入和合法状态的绝对值小于 2 的 128 次方，精确计算，禁止截断溢出。

## 旧代码与调用约定

```python
def decide(start, end, first, last, reset):
    return 2 if reset else 1 if first<=end else 0

def left(start, end, first, last, reset, q):
    return first if q else start

def right(start, end, first, last, reset, q):
    return last if q==2 else max(end,last) if q==1 else end
```

输入第一项为初始状态 (start, end)，其余各项为事件。每次按形参顺序将当前状态与事件展开传给 decide 得到 q。
left 与 right 均使用同一份更新前参数并追加 q。两者的返回值依次组成新状态。每次都记录 [q, 新 start, 新 end]。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((4, 7), (3, 6, False), (8, 9, False), (6, 2, True))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((2, 5), (3, 4, False), (6, 7, False), (0, 0, True))
-> ((1, 2, 5), (1, 2, 7), (2, 0, 0))
```
