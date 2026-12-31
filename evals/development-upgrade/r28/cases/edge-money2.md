# 受理与撤销预留款

修复金额预留与撤销处理。另有旧界面文案，仍显示撤销也有上限。

## 契约

available 是可用余额，held 是预留款。reserve 为真时尽可能多地预留，最多取 amount，不能超过 available，也不能使预留款超过 cap。cap 为 None 表示不限。若现有 held 已达上限，新增为 0。reserve 为假时，按 amount 和 held 中较小者撤销，撤销不受 cap 限制。q 为预留款有符号变化量。仅 commit 为真才在两账户间转移。

未指定更新的字段保持原值。标志取布尔值，其余输入和状态除另有说明外均为非负整数，绝对值小于 2 的 128 次方，按精确整数计算。旧建议与本契约冲突时以本契约为准。

## 旧实现与输入

```python
def decide(available, held, amount, cap, reserve, commit):
    return min(available,amount,cap or amount) if reserve else -amount

def left(available, held, amount, cap, reserve, commit, q):
    return available-q if commit else available

def right(available, held, amount, cap, reserve, commit, q):
    return held+q if q else held
```

下列首项是初态 (available, held)，其余各项依次为事件。先把当前状态和一个事件按顺序展开传给 decide 得到 q。left 和 right 都使用更新前的参数并追加同一个 q，两者返回值组成下一状态。每一步记录 [q, 新 available, 新 held]。

```text
((3, 5), (2, 6, True, False), (4, 0, True, True), (9, 0, False, True), (2, None, True, True))
```

## 作答

answer 仅含 before、after、edits。before 为上述输入按旧代码逐步执行的完整记录数组，旧状态即使违规也继续传递。after 为同一初态和事件下按契约执行的完整记录数组。edits 是错误函数名到修复后返回表达式字符串的对象，只改有误的函数。判断 left 和 right 是否有误时使用契约规定的 q，不能依赖旧 decide 的错误。

每个表达式最多 500 个 ASCII 字符、120 个 Python AST 节点（包括表达式根、运算符、名称上下文）。只允许单行返回表达式，省略 return，不含注释或赋值。可使用当前参数、整数、True、False、None、括号、+、-、*、//（向下取整）、%、相等与大小比较、is None、is not None、and、or、not、条件表达式、至少两个位置参数的 min 或 max。布尔值与整数严格区分，JSON 中 None 写作 null。

## 公开检查

核对 before 和修复后以下独立样例的完整记录。所有合法输入都须满足契约。

```text
((2, 1), (3, 2, True, True), (4, 0, False, False))
-> ((1, 1, 2), (-2, 1, 2))
```
