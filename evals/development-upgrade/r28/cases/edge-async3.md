# 进度条与撤销许可

检查显示进度的数值，再修复权限变更后的异步更新。

## 契约

limit 是当前许可终点，progress 为进度。revoke 为真时优先将许可终点缩至原 limit 与 edge 中的较小值，进度取原进度和新终点中的较小值，q 为 2，即使没有变化也如此。其余消息要求 edge 等于当前 limit，且 point 严格超过进度但不超过 limit，满足时更新进度，q 为 1。否则 q 为 0。合法状态下 progress 不超过 limit。

未指定更新的字段保持原值。标志取布尔值，其余输入和状态除另有说明外均为非负整数，绝对值小于 2 的 128 次方，按精确整数计算。旧建议与本契约冲突时以本契约为准。

## 旧实现与输入

```python
def decide(limit, progress, edge, point, revoke):
    return 2 if revoke else 1 if edge==limit and point>progress else 0

def left(limit, progress, edge, point, revoke, q):
    return edge if q==2 else limit

def right(limit, progress, edge, point, revoke, q):
    return point if q==1 else progress
```

下列首项是初态 (limit, progress)，其余各项依次为事件。先把当前状态和一个事件按顺序展开传给 decide 得到 q。left 和 right 都使用更新前的参数并追加同一个 q，两者返回值组成下一状态。每一步记录 [q, 新 limit, 新 progress]。

```text
((7, 5), (7, 8, False), (3, 8, True), (6, 0, True), (3, 2, False))
```

## 作答

answer 仅含 before、after、edits。before 为上述输入按旧代码逐步执行的完整记录数组，旧状态即使违规也继续传递。after 为同一初态和事件下按契约执行的完整记录数组。edits 是错误函数名到修复后返回表达式字符串的对象，只改有误的函数。判断 left 和 right 是否有误时使用契约规定的 q，不能依赖旧 decide 的错误。

每个表达式最多 500 个 ASCII 字符、120 个 Python AST 节点（包括表达式根、运算符、名称上下文）。只允许单行返回表达式，省略 return，不含注释或赋值。可使用当前参数、整数、True、False、None、括号、+、-、*、//（向下取整）、%、相等与大小比较、is None、is not None、and、or、not、条件表达式、至少两个位置参数的 min 或 max。布尔值与整数严格区分，JSON 中 None 写作 null。

## 公开检查

核对 before 和修复后以下独立样例的完整记录。所有合法输入都须满足契约。

```text
((6, 1), (6, 6, False), (1, 0, True))
-> ((1, 6, 6), (2, 1, 1))
```
