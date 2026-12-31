# 集章兑换与清零

修复分批消费的积分兑换。只纠正说明中‘归零优先’的表述，不改其他业务。

## 契约

stamps 为未兑换章数，gifts 为累计奖品数。收下本次新增的 added 枚章后，按每 group 枚兑换一件，group 为正整数。在配额内尽可能多地兑换，每次最多兑换 quota 件，quota 为 None 时不限。q 为本次实际兑换数。兑换后将 q 计入 gifts。expire 为真时丢弃所有剩余章，否则全部留到下一次，超出本次兑换配额的章也保留。

未指定更新的字段保持原值。标志取布尔值，其余输入和状态除另有说明外均为非负整数，绝对值小于 2 的 128 次方，按精确整数计算。旧建议与本契约冲突时以本契约为准。涉及文字校对的部分已由编辑处理，仅提交程序部分的结果。

## 旧实现与输入

```python
def decide(stamps, gifts, added, group, quota, expire):
    return added//group

def left(stamps, gifts, added, group, quota, expire, q):
    return 0 if expire else stamps+added-q*group

def right(stamps, gifts, added, group, quota, expire, q):
    return 0 if expire else gifts+q
```

下列首项是初态 (stamps, gifts)，其余各项依次为事件。先把当前状态和一个事件按顺序展开传给 decide 得到 q。left 和 right 都使用更新前的参数并追加同一个 q，两者返回值组成下一状态。每一步记录 [q, 新 stamps, 新 gifts]。

```text
((3, 1), (6, 4, 1, False), (1, 2, 0, False), (2, 4, None, True), (3, 1, 2, False))
```

## 作答

answer 仅含 before、after、edits。before 为上述输入按旧代码逐步执行的完整记录数组，旧状态即使违规也继续传递。after 为同一初态和事件下按契约执行的完整记录数组。edits 是错误函数名到修复后返回表达式字符串的对象，只改有误的函数。判断 left 和 right 是否有误时使用契约规定的 q，不能依赖旧 decide 的错误。

每个表达式最多 500 个 ASCII 字符、120 个 Python AST 节点（包括表达式根、运算符、名称上下文）。只允许单行返回表达式，省略 return，不含注释或赋值。可使用当前参数、整数、True、False、None、括号、+、-、*、//（向下取整）、%、相等与大小比较、is None、is not None、and、or、not、条件表达式、至少两个位置参数的 min 或 max。布尔值与整数严格区分，JSON 中 None 写作 null。

## 公开检查

核对 before 和修复后以下独立样例的完整记录。所有合法输入都须满足契约。

```text
((2, 0), (4, 3, 1, False), (0, 2, None, True))
-> ((1, 3, 1), (1, 0, 2))
```
