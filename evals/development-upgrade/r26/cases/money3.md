# 分档定价跨越额度

状态是累计用量 used 和累计金额 billed（分）。事件包含本次用量 n、低价档累计额度 limit 与累计预算 budget（分）。

- 累计用量的前 limit 单位每单位 7 厘，此后每单位 13 厘。按旧用量确定本次用量的分档，只对本次各档合计金额一次性向上取整到分（10 厘为 1 分），得到 q。
- budget 为 None 或 billed + q 不超过 budget 时，分别将 n 与 q 累加到状态。零预算有效。

未指定变更的字段均保持原值，即使拒绝更新也照常输出 q。除明确说明外，数值是非负整数，标志为布尔值。输入和合法状态的绝对值小于 2 的 128 次方，精确计算，禁止截断溢出。

## 旧代码与调用约定

```python
def decide(used, billed, n, limit, budget):
    return (n*7+9)//10 if used<limit else (n*13+9)//10

def left(used, billed, n, limit, budget, q):
    return used+n if budget is None or billed+q<=budget else used

def right(used, billed, n, limit, budget, q):
    return billed+q if not budget or billed+q<=budget else billed
```

输入第一项为初始状态 (used, billed)，其余各项为事件。每次按形参顺序将当前状态与事件展开传给 decide 得到 q。
left 与 right 均使用同一份更新前参数并追加 q。两者的返回值依次组成新状态。每次都记录 [q, 新 used, 新 billed]。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((2, 1), (3, 3, 0), (5, 6, 8))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((1, 0), (4, 3, 0), (4, 3, 4), (3, 5, None))
-> ((4, 1, 0), (4, 5, 4), (4, 8, 8))
```
