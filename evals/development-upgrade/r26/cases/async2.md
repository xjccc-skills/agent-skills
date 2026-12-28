# 异步日志的断点恢复

状态是已保存版本 saved 与暂存版本 draft（None 表示空，否则严格大于 saved）。处理事件 (version, commit, intact)。

- 损坏的事件（intact 为假）优先处理，q 为 3，清空暂存。
- 完整的提交事件（commit 为真）仅在 version 与非空暂存版本相同时生效，q 为 2，保存该版本并清空暂存。
- 完整的非提交事件仅在 version 严格大于 saved 及任何已有暂存版本时生效，q 为 1，用该版本替换暂存。
- 未生效时 q 为 0。

未指定变更的字段均保持原值，即使拒绝更新也照常输出 q。除明确说明外，数值是非负整数，标志为布尔值。输入和合法状态的绝对值小于 2 的 128 次方，精确计算，禁止截断溢出。

## 旧代码与调用约定

```python
def decide(saved, draft, version, commit, intact):
    return 2 if commit and version>saved else 1 if version>saved else 0

def left(saved, draft, version, commit, intact, q):
    return version if q==2 else saved

def right(saved, draft, version, commit, intact, q):
    return version if q==1 else draft
```

输入第一项为初始状态 (saved, draft)，其余各项为事件。每次按形参顺序将当前状态与事件展开传给 decide 得到 q。
left 与 right 均使用同一份更新前参数并追加 q。两者的返回值依次组成新状态。每次都记录 [q, 新 saved, 新 draft]。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((2, None), (4, False, True), (3, True, True), (4, True, False))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((1, 2), (3, False, True), (2, True, True), (3, True, True))
-> ((1, 1, 3), (0, 1, 3), (2, 3, None))
```
