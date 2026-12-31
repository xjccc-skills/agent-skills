# 奇偶舍入与补收

审查变更并修复金额换算。验收单要求恰好一半取偶数，覆盖旧的无条件进位规则。

## 契约

total 是已入账整数，rejected 是拒绝次数。ticks 为有符号整数，scale 为正整数。q 为 ticks 除以 scale 后最接近的整数，平局时取偶数。若 total 加 q 在闭区间 [0, ceiling] 内则入账，否则只增加一次拒绝计数并仍返回 q。ceiling 为 None 时无上界。

未指定更新的字段保持原值。标志取布尔值，其余输入和状态除另有说明外均为非负整数，绝对值小于 2 的 128 次方，按精确整数计算。旧建议与本契约冲突时以本契约为准。

## 旧实现与输入

```python
def decide(total, rejected, ticks, scale, ceiling):
    return (2*ticks+scale)//(2*scale)

def left(total, rejected, ticks, scale, ceiling, q):
    return total+q if total+q>=0 else total

def right(total, rejected, ticks, scale, ceiling, q):
    return rejected+1 if total+q<0 or ceiling is not None and total+q>ceiling else rejected
```

下列首项是初态 (total, rejected)，其余各项依次为事件。先把当前状态和一个事件按顺序展开传给 decide 得到 q。left 和 right 都使用更新前的参数并追加同一个 q，两者返回值组成下一状态。每一步记录 [q, 新 total, 新 rejected]。

```text
((2, 0), (-3, 2, None), (5, 2, 2), (7, 2, 5), (-1, 2, 0))
```

## 作答

answer 仅含 before、after、edits。before 为上述输入按旧代码逐步执行的完整记录数组，旧状态即使违规也继续传递。after 为同一初态和事件下按契约执行的完整记录数组。edits 是错误函数名到修复后返回表达式字符串的对象，只改有误的函数。判断 left 和 right 是否有误时使用契约规定的 q，不能依赖旧 decide 的错误。

每个表达式最多 500 个 ASCII 字符、120 个 Python AST 节点（包括表达式根、运算符、名称上下文）。只允许单行返回表达式，省略 return，不含注释或赋值。可使用当前参数、整数、True、False、None、括号、+、-、*、//（向下取整）、%、相等与大小比较、is None、is not None、and、or、not、条件表达式、至少两个位置参数的 min 或 max。布尔值与整数严格区分，JSON 中 None 写作 null。

## 公开检查

核对 before 和修复后以下独立样例的完整记录。所有合法输入都须满足契约。

```text
((1, 1), (1, 2, 1), (-5, 2, 0))
-> ((0, 1, 1), (-2, 1, 2))
```
