# 抵用次数先于扣款

旧帮助页主张零元单不扣次数。修复金额结算，再审查变更是否符合现行规则。

## 契约

free 是剩余抵用次数，cash 是余额。每笔 count 件，先用抵用次数逐件全额抵扣，剩余件数按 unit 元一件。若有剩余件数，再收一次固定费用 fee。q 为应付总额。仅 confirm 为真且余额足够时，消耗本次使用的抵用次数并扣除 q，零元单同样执行。

未指定更新的字段保持原值。标志取布尔值，其余输入和状态除另有说明外均为非负整数，绝对值小于 2 的 128 次方，按精确整数计算。旧建议与本契约冲突时以本契约为准。

## 旧实现与输入

```python
def decide(free, cash, count, unit, fee, confirm):
    return max(0,count-free)*unit+fee

def left(free, cash, count, unit, fee, confirm, q):
    return max(0,free-count) if q and confirm else free

def right(free, cash, count, unit, fee, confirm, q):
    return cash-q if confirm and cash>=q else cash
```

下列首项是初态 (free, cash)，其余各项依次为事件。先把当前状态和一个事件按顺序展开传给 decide 得到 q。left 和 right 都使用更新前的参数并追加同一个 q，两者返回值组成下一状态。每一步记录 [q, 新 free, 新 cash]。

```text
((3, 9), (1, 2, 2, True), (6, 4, 1, True), (3, 8, 1, True), (1, 0, 0, False))
```

## 作答

answer 仅含 before、after、edits。before 为上述输入按旧代码逐步执行的完整记录数组，旧状态即使违规也继续传递。after 为同一初态和事件下按契约执行的完整记录数组。edits 是错误函数名到修复后返回表达式字符串的对象，只改有误的函数。判断 left 和 right 是否有误时使用契约规定的 q，不能依赖旧 decide 的错误。

每个表达式最多 500 个 ASCII 字符、120 个 Python AST 节点（包括表达式根、运算符、名称上下文）。只允许单行返回表达式，省略 return，不含注释或赋值。可使用当前参数、整数、True、False、None、括号、+、-、*、//（向下取整）、%、相等与大小比较、is None、is not None、and、or、not、条件表达式、至少两个位置参数的 min 或 max。布尔值与整数严格区分，JSON 中 None 写作 null。

## 公开检查

核对 before 和修复后以下独立样例的完整记录。所有合法输入都须满足契约。

```text
((1, 5), (1, 2, 1, True), (2, 2, 1, True))
-> ((0, 0, 5), (5, 0, 0))
```
