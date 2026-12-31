# 目录中的缩略图编号

只修正一处显示值的选择，不更改资源文件。preview 是本地预览编号，cover 是封面编号，两者均为非负整数或 None。启用预览（enabled 为真）时优先显示已提供的 preview，否则用 cover。两者都不可用才返回 None。编号 0 表示内置图，不能视为缺失。

## 旧代码和不可改的调用规则

```python
def display(preview, cover, enabled):
    return preview or cover
```

每个元组都是一次独立的 display 调用，按原顺序记录返回值。
除明确标注的布尔值和 None 外，数值均为整数。

## 交卷

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整输出数组，保留旧行为。
Python 元组写成 JSON 数组，None 写 null，布尔值与整数严格区分。

```text
((0, 3, True), (1, 7, False), (None, 0, False))
```

edits 是对象，只为有错的函数填写函数名及修复后的一行 Python 返回表达式字符串，不改变接口。
正确函数必须省略。若全都正确，提交空对象。每条表达式至多 500 个 ASCII 字符、120 个 AST 节点。
不用 return、注释或赋值。只允许本函数形参、整数、True、False、None、括号、
`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、`and or not`、条件表达式和至少两个位置参数的 min、max。
不得使用 is True 等其他身份比较。

## 公开检查

核对 before 以及修复后下列样例的完整输出。所有合法输入均需满足规范。

```text
((None, 8, True), (3, 8, False))
-> (8, 8)
```
