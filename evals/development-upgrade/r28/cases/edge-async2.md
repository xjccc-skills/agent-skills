# 同批回执与清空草稿

修复异步草稿回执处理，并审查变更在同时取消和确认时的行为。

## 契约

pending 是未确认编号或 None，stored 为已保存值。消息携带 key、可空的 data、取消标志 cancel、确认标志 done。仅 key 匹配 pending 才能生效。取消优先，清空 pending 并保留 stored，q 为 2。否则仅在已确认且 data 非 None 时清空 pending 并保存 data，q 为 1。其他情况 q 为 0。

未指定更新的字段保持原值。标志取布尔值，其余输入和状态除另有说明外均为非负整数，绝对值小于 2 的 128 次方，按精确整数计算。旧建议与本契约冲突时以本契约为准。

## 旧实现与输入

```python
def decide(pending, stored, key, data, cancel, done):
    return 1 if done and key==pending else 2 if cancel else 0

def left(pending, stored, key, data, cancel, done, q):
    return None if q else pending

def right(pending, stored, key, data, cancel, done, q):
    return data if q==1 and data else stored
```

下列首项是初态 (pending, stored)，其余各项依次为事件。先把当前状态和一个事件按顺序展开传给 decide 得到 q。left 和 right 都使用更新前的参数并追加同一个 q，两者返回值组成下一状态。每一步记录 [q, 新 pending, 新 stored]。

```text
((0, 7), (1, 1, True, True), (0, None, False, True), (0, 0, False, True), (0, 2, True, True))
```

## 作答

answer 仅含 before、after、edits。before 为上述输入按旧代码逐步执行的完整记录数组，旧状态即使违规也继续传递。after 为同一初态和事件下按契约执行的完整记录数组。edits 是错误函数名到修复后返回表达式字符串的对象，只改有误的函数。判断 left 和 right 是否有误时使用契约规定的 q，不能依赖旧 decide 的错误。

每个表达式最多 500 个 ASCII 字符、120 个 Python AST 节点（包括表达式根、运算符、名称上下文）。只允许单行返回表达式，省略 return，不含注释或赋值。可使用当前参数、整数、True、False、None、括号、+、-、*、//（向下取整）、%、相等与大小比较、is None、is not None、and、or、not、条件表达式、至少两个位置参数的 min 或 max。布尔值与整数严格区分，JSON 中 None 写作 null。

## 公开检查

核对 before 和修复后以下独立样例的完整记录。所有合法输入都须满足契约。

```text
((2, 9), (2, 1, True, True), (2, 5, False, True))
-> ((2, None, 9), (0, None, 9))
```
