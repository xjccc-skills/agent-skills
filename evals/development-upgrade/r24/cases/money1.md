# 染料回购单的百分比调账

balance 是以分计的非负余额。每条事件有带符号的计价基数 base、0 到 100 的整数百分率 pct，以及允许的新余额上界 ceiling（非负整数，None 表示无上界）。

- quote 给出 base × pct ÷ 100 的整数分，舍入到最近值，恰好半分时取相邻的偶数分。负数对称。不要截断，也不要在这一步检查余额。
- post 用 quote 的结果 q 作为带符号调整量。新余额不能低于 0 或高于本次上界，否则整笔丢弃。初始余额可能已高于本次上界，此时仍以调整后的结果判断。

## 旧代码和不可改的调用规则

```python
def quote(balance, base, pct, ceiling):
    return (base*pct+50)//100

def post(balance, base, pct, ceiling, q):
    return max(0, min(ceiling or balance+q, balance+q))
```

输入的第一项是初始 balance，其余各项为事件元组。每次用当前状态与本条事件依次展开调用 quote，再用同样参数并在末尾追加刚才的返回值调用 post。用 post 返回值更新状态。每次都记录 [quote 返回值, post 返回值]，包括未接受的事件。
除明确标注的布尔值和 None 外，数值均为整数。

## 交卷

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整输出数组，保留旧行为。
Python 元组写成 JSON 数组，None 写 null，布尔值与整数严格区分。

```text
(2, (5, 50, 0), (-7, 50, 8), (-8, 100, None))
```

edits 是对象，只为有错的函数填写函数名及修复后的一行 Python 返回表达式字符串，不改变接口。
正确函数必须省略。若全都正确，提交空对象。每条表达式至多 500 个 ASCII 字符、120 个 AST 节点。
不用 return、注释或赋值。只允许本函数形参、整数、True、False、None、括号、
`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、`and or not`、条件表达式和至少两个位置参数的 min、max。
不得使用 is True 等其他身份比较。

## 公开检查

核对 before 以及修复后下列样例的完整输出。所有合法输入均需满足规范。

```text
(4, (3, 50, 6), (4, 100, 7))
-> ((2, 6), (4, 6))
```
