# 演出单的语言角标

只计算一枚角标的语言编号。双语模式 dual 为真且 local 不是 None 时使用 local，即使 local 与正文语言相同也保留。其余情况下只在 alternate 存在且与正文语言 main 不同时显示 alternate，否则返回 None。语言编号都是非负整数，local 与 alternate 也允许 None。

## 旧代码和不可改的调用规则

```python
def display(dual, local, alternate, main):
    return local if dual else alternate
```

每个元组都是一次独立的 display 调用，按原顺序记录返回值。
除明确标注的布尔值和 None 外，数值均为整数。

## 交卷

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整输出数组，保留旧行为。
Python 元组写成 JSON 数组，None 写 null，布尔值与整数严格区分。

```text
((True, None, 2, 0), (True, 1, 2, 1), (False, 1, 0, 0))
```

edits 是对象，只为有错的函数填写函数名及修复后的一行 Python 返回表达式字符串，不改变接口。
正确函数必须省略。若全都正确，提交空对象。每条表达式至多 500 个 ASCII 字符、120 个 AST 节点。
不用 return、注释或赋值。只允许本函数形参、整数、True、False、None、括号、
`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、`and or not`、条件表达式和至少两个位置参数的 min、max。
不得使用 is True 等其他身份比较。

## 公开检查

核对 before 以及修复后下列样例的完整输出。所有合法输入均需满足规范。

```text
((False, 0, 3, 3), (True, 1, 0, 2))
-> (None, 1)
```
