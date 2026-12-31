# 抢占与撤销异步租约

状态是截止时刻 until 和持有者 holder（None 表示无人，编号 0 有效）。按非递减时刻处理事件 (now, key, length, cancel)。

- 撤销请求 cancel 仅在 key 匹配 holder 时生效，即使已到期也如此。q 为 2，将截止时刻设为 now 并清空持有者。
- 非撤销请求仅在 length 为正，且已到期（now 不小于 until）或同一持有者续期时生效。q 为 1，取 now 与原截止时刻中较晚者，向后延长 length，并将持有者设为 key。
- 未生效时 q 为 0。

未指定变更的字段均保持原值，即使拒绝更新也照常输出 q。除明确说明外，数值是非负整数，标志为布尔值。输入和合法状态的绝对值小于 2 的 128 次方，精确计算，禁止截断溢出。

## 旧代码与调用约定

```python
def decide(until, holder, now, key, length, cancel):
    return 2 if cancel else 1 if now>=until else 0

def left(until, holder, now, key, length, cancel, q):
    return now+length if q==1 else now if q==2 else until

def right(until, holder, now, key, length, cancel, q):
    return key if q==1 else None if q==2 else holder
```

输入第一项为初始状态 (until, holder)，其余各项为事件。每次按形参顺序将当前状态与事件展开传给 decide 得到 q。
left 与 right 均使用同一份更新前参数并追加 q。两者的返回值依次组成新状态。每次都记录 [q, 新 until, 新 holder]。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((8, 1), (5, 1, 3, False), (7, 3, 1, True), (9, 0, 0, False))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((6, 0), (3, 0, 1, False), (4, 2, 2, True), (7, 1, 4, False))
-> ((1, 7, 0), (0, 7, 0), (1, 11, 1))
```
