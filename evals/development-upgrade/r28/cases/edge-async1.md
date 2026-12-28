# 备份修订与强制替换

仅校对日志中的状态名称。随后修复异步快照恢复，禁止旧内容无条件覆盖。

## 契约

saved 为版本，value 为当前内容。仅接受 intact 为真且 incoming 非 None 的快照。合格快照仅在版本 version 严格更高或 force 为真时替换，两种情况下同时更新版本与内容。若版本和内容均相同则无操作。q 为 0 表示无操作，1 表示向前替换，2 表示同版本或向后替换。

未指定更新的字段保持原值。标志取布尔值，其余输入和状态除另有说明外均为非负整数，绝对值小于 2 的 128 次方，按精确整数计算。旧建议与本契约冲突时以本契约为准。涉及文字校对的部分已由编辑处理，仅提交程序部分的结果。

## 旧实现与输入

```python
def decide(saved, value, version, incoming, intact, force):
    return 2 if force else 1 if version>saved and intact else 0

def left(saved, value, version, incoming, intact, force, q):
    return version if q else saved

def right(saved, value, version, incoming, intact, force, q):
    return incoming if q and incoming else value
```

下列首项是初态 (saved, value)，其余各项依次为事件。先把当前状态和一个事件按顺序展开传给 decide 得到 q。left 和 right 都使用更新前的参数并追加同一个 q，两者返回值组成下一状态。每一步记录 [q, 新 saved, 新 value]。

```text
((3, 4), (2, 1, False, True), (4, 0, True, True), (4, 0, True, True), (3, 2, True, True))
```

## 作答

answer 仅含 before、after、edits。before 为上述输入按旧代码逐步执行的完整记录数组，旧状态即使违规也继续传递。after 为同一初态和事件下按契约执行的完整记录数组。edits 是错误函数名到修复后返回表达式字符串的对象，只改有误的函数。判断 left 和 right 是否有误时使用契约规定的 q，不能依赖旧 decide 的错误。

每个表达式最多 500 个 ASCII 字符、120 个 Python AST 节点（包括表达式根、运算符、名称上下文）。只允许单行返回表达式，省略 return，不含注释或赋值。可使用当前参数、整数、True、False、None、括号、+、-、*、//（向下取整）、%、相等与大小比较、is None、is not None、and、or、not、条件表达式、至少两个位置参数的 min 或 max。布尔值与整数严格区分，JSON 中 None 写作 null。

## 公开检查

核对 before 和修复后以下独立样例的完整记录。所有合法输入都须满足契约。

```text
((2, 1), (1, 0, True, True), (2, None, True, False))
-> ((2, 1, 0), (0, 1, 0))
```
