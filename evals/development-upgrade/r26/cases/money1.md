# 正负款项的偶数舍入

状态是余额 balance 与入账次数 count。每次传入有符号金额 ticks 和余额上限 cap。

- q 为 ticks 除以 100 后取最近整数，恰好一半时取相邻偶数。负数同理。
- 若 balance + q 非负且不超过 cap，则更新余额并计一次，q 为零也计。None 表示不限上限，0 是真实上限。

未指定变更的字段均保持原值，即使拒绝更新也照常输出 q。除明确说明外，数值是非负整数，标志为布尔值。输入和合法状态的绝对值小于 2 的 128 次方，精确计算，禁止截断溢出。

## 旧代码与调用约定

```python
def decide(balance, count, ticks, cap):
    return (ticks+50)//100

def left(balance, count, ticks, cap, q):
    return balance+q if cap is None or balance+q<=cap else balance

def right(balance, count, ticks, cap, q):
    return count+1 if 0<=balance+q and (cap is None or balance+q<=cap) else count
```

输入第一项为初始状态 (balance, count)，其余各项为事件。每次按形参顺序将当前状态与事件展开传给 decide 得到 q。
left 与 right 均使用同一份更新前参数并追加 q。两者的返回值依次组成新状态。每次都记录 [q, 新 balance, 新 count]。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((1, 0), (50, None), (-250, None), (101, 2))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((2, 0), (50, 2), (-351, None), (199, 4))
-> ((0, 2, 1), (-4, 2, 1), (2, 4, 2))
```
