# 跨精度对账中的零值

状态为通过对账的总金额（分） total 与差异笔数 rejected。事件为账面金额 cents（分）、实收金额 mills（厘，可能为 None）与确认标志 confirmed。1 分等于 10 厘。

- 未确认或缺少实收金额时 q 为 None。
- 其余情况 q 是以厘计的实收减账面之差。若 q 为零则 total 增加 cents，否则 rejected 加一。零是有效的实收金额。

未指定变更的字段均保持原值，即使拒绝更新也照常输出 q。除明确说明外，数值是非负整数，标志为布尔值。输入和合法状态的绝对值小于 2 的 128 次方，精确计算，禁止截断溢出。

## 旧代码与调用约定

```python
def decide(total, rejected, cents, mills, confirmed):
    return mills-10*cents if confirmed and mills else None

def left(total, rejected, cents, mills, confirmed, q):
    return total+cents if not q else total

def right(total, rejected, cents, mills, confirmed, q):
    return rejected+1 if q is not None and q!=0 else rejected
```

输入第一项为初始状态 (total, rejected)，其余各项为事件。每次按形参顺序将当前状态与事件展开传给 decide 得到 q。
left 与 right 均使用同一份更新前参数并追加 q。两者的返回值依次组成新状态。每次都记录 [q, 新 total, 新 rejected]。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((1, 0), (4, 0, True), (10, 100, False), (3, 31, True))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((0, 0), (2, 20, True), (3, None, True), (2, 0, True))
-> ((0, 2, 0), (None, 2, 0), (-20, 2, 1))
```
