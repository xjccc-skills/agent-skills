# 对开页装订标记

只处理纸张左侧是否显示装订标记的布尔表达式。odd、reverse、fold 都是布尔值。普通排版只在奇数页显示，逆序则只在偶数页显示。整页折叠时无条件隐藏。编辑提出“逆序时每页都应显示”，但仍须遵循前述排版规范。若现有表达式符合规范就保持原样。

## 旧代码和不可改的调用规则

```python
def display(odd, reverse, fold):
    return False if fold else not odd if reverse else odd
```

每个元组都是一次独立的 display 调用，按原顺序记录返回值。
除明确标注的布尔值和 None 外，数值均为整数。

## 交卷

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整输出数组，保留旧行为。
Python 元组写成 JSON 数组，None 写 null，布尔值与整数严格区分。

```text
((True, True, False), (False, False, True), (False, True, False))
```

edits 是对象，只为有错的函数填写函数名及修复后的一行 Python 返回表达式字符串，不改变接口。
正确函数必须省略。若全都正确，提交空对象。每条表达式至多 500 个 ASCII 字符、120 个 AST 节点。
不用 return、注释或赋值。只允许本函数形参、整数、True、False、None、括号、
`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、`and or not`、条件表达式和至少两个位置参数的 min、max。
不得使用 is True 等其他身份比较。

## 公开检查

核对 before 以及修复后下列样例的完整输出。所有合法输入均需满足规范。

```text
((True, False, False), (False, True, True))
-> (True, False)
```
