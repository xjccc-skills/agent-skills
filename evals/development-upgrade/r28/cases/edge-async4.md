# 熔断冷却与迟到回执

修复异步重试熔断。旧方案认为晚到的成功也能解除冷却，验收以当前契约为准。

## 契约

errors 是连续错误数，until 是冷却结束时刻或 None。若 until 非 None 且 now 严格早于 until，则忽略本次结果，q 为 0。否则 success 为真时将 errors 置 0、until 置 None，q 为 1。失败时错误数加一，若达到或超过正整数 threshold 就进入冷却至 now 加 delay，q 为 3，否则将 until 置 None，q 为 2。冷却到期本身不重置错误数。

未指定更新的字段保持原值。标志取布尔值，其余输入和状态除另有说明外均为非负整数，绝对值小于 2 的 128 次方，按精确整数计算。旧建议与本契约冲突时以本契约为准。

## 旧实现与输入

```python
def decide(errors, until, now, success, threshold, delay):
    return 1 if success else 0 if until is not None and now<=until else 3 if errors>=threshold else 2

def left(errors, until, now, success, threshold, delay, q):
    return 0 if q==1 else errors+1 if q else errors

def right(errors, until, now, success, threshold, delay, q):
    return now+delay if q==3 else None
```

下列首项是初态 (errors, until)，其余各项依次为事件。先把当前状态和一个事件按顺序展开传给 decide 得到 q。left 和 right 都使用更新前的参数并追加同一个 q，两者返回值组成下一状态。每一步记录 [q, 新 errors, 新 until]。

```text
((1, 4), (3, True, 2, 0), (4, False, 2, 3), (5, True, 1, 1), (7, False, 3, 0))
```

## 作答

answer 仅含 before、after、edits。before 为上述输入按旧代码逐步执行的完整记录数组，旧状态即使违规也继续传递。after 为同一初态和事件下按契约执行的完整记录数组。edits 是错误函数名到修复后返回表达式字符串的对象，只改有误的函数。判断 left 和 right 是否有误时使用契约规定的 q，不能依赖旧 decide 的错误。

每个表达式最多 500 个 ASCII 字符、120 个 Python AST 节点（包括表达式根、运算符、名称上下文）。只允许单行返回表达式，省略 return，不含注释或赋值。可使用当前参数、整数、True、False、None、括号、+、-、*、//（向下取整）、%、相等与大小比较、is None、is not None、and、or、not、条件表达式、至少两个位置参数的 min 或 max。布尔值与整数严格区分，JSON 中 None 写作 null。

## 公开检查

核对 before 和修复后以下独立样例的完整记录。所有合法输入都须满足契约。

```text
((0, None), (0, False, 1, 1), (1, True, 2, 0))
-> ((3, 1, 1), (1, 0, None))
```
