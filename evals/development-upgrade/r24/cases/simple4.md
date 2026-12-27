# 诗集中的段间空行

只修正排版器给出的空行数。三个参数均为布尔值。页首 top 为真时一律 0 行。其余位置小节开头 stanza 为真时空 2 行；普通行若紧随引文（quote 为真）则空 1 行，否则 0 行。两种间距同时适用时取更大的值。

## 旧代码和不可改的调用规则

```python
def display(top, stanza, quote):
    return 2 if stanza else 1 if quote and not top else 0
```

每个元组都是一次独立的 display 调用，按原顺序记录返回值。
除明确标注的布尔值和 None 外，数值均为整数。

## 交卷

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整输出数组，保留旧行为。
Python 元组写成 JSON 数组，None 写 null，布尔值与整数严格区分。

```text
((True, True, False), (False, True, True), (True, False, True))
```

edits 是对象，只为有错的函数填写函数名及修复后的一行 Python 返回表达式字符串，不改变接口。
正确函数必须省略。若全都正确，提交空对象。每条表达式至多 500 个 ASCII 字符、120 个 AST 节点。
不用 return、注释或赋值。只允许本函数形参、整数、True、False、None、括号、
`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、`and or not`、条件表达式和至少两个位置参数的 min、max。
不得使用 is True 等其他身份比较。

## 公开检查

核对 before 以及修复后下列样例的完整输出。所有合法输入均需满足规范。

```text
((False, False, True), (False, True, False))
-> (1, 2)
```
