# 线路切换后复用工单编号

修复异步调度。状态为当前代 epoch、待处理编号 pending。None 表示无待处理项，编号可以是 0。事件依次为类型 kind、代 generation、工单编号 key 和权限 enabled。

- 类型 3 仅当代严格更新时生效，q 为 3，切换代并清空待处理项。
- 类型 1 仅当同代、有权限且无待处理项时生效，q 为 1，记下 key。
- 类型 2 仅当同代且有编号匹配的待处理项时生效，q 为 2，清空待处理项。撤销权限不影响已有回执。
- 其他情况一律忽略，q 为 0。未指定变化的字段保持不变。

## 旧代码与调用约定

```python
def decide(epoch, pending, kind, generation, key, enabled):
    return 3 if kind == 3 else 1 if kind == 1 and enabled else 2 if pending == key else 0

def left(epoch, pending, kind, generation, key, enabled, q):
    return generation if q == 3 else epoch

def right(epoch, pending, kind, generation, key, enabled, q):
    return key if q == 1 else None if q == 2 else pending
```

除明确说明外，数值是非负整数，标志为布尔值。输入第一项是 (epoch, pending) 初始状态，其余各项为事件。
将当前状态与事件展开传给 decide 得到 q。left 和 right 都用同一份更新前的参数，末尾追加 q。
它们的返回值依次组成新状态。每次记录 [q, 新 epoch, 新 pending]，包括忽略或拒绝的事件。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((1, 0), (3, 2, 5, False), (2, 1, 0, True))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((1, None), (1, 1, 2, True), (2, 1, 2, True))
-> ((1, 1, 2), (2, 1, None))
```
