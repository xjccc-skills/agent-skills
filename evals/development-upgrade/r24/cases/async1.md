# 流式字典的连续落盘游标

state 是连续落盘至哪一条的编号，初始可为 −1（尚未写入）。异步回执携带闭区间 lo 到 hi，满足 0 ≤ lo ≤ hi。stream 是当前流编号，source 是回执的流编号，均为非负整数。ok 是布尔值。

- admit 仅接受同一流、写入成功并且覆盖下一个缺失编号的回执。允许与已落盘部分重叠。返回严格布尔值。
- post 只在 admit 的返回值 accepted 为真时推进到该区间末尾。跳号回执直接丢弃，不缓存，不因后来补齐一段而自动推进。

## 旧代码和不可改的调用规则

```python
def admit(state, stream, source, lo, hi, ok):
    return ok and hi > state

def post(state, stream, source, lo, hi, ok, accepted):
    return max(hi,state) if accepted else state
```

输入的第一项是初始 state，其余各项为事件元组。每次用当前状态与本条事件依次展开调用 admit，再用同样参数并在末尾追加刚才的返回值调用 post。用 post 返回值更新状态。每次都记录 [admit 返回值, post 返回值]，包括未接受的事件。
除明确标注的布尔值和 None 外，数值均为整数。

## 交卷

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整输出数组，保留旧行为。
Python 元组写成 JSON 数组，None 写 null，布尔值与整数严格区分。

```text
(-1, (0, 0, 2, 3, True), (0, 0, 0, 2, True), (0, 1, 1, 6, True))
```

edits 是对象，只为有错的函数填写函数名及修复后的一行 Python 返回表达式字符串，不改变接口。
正确函数必须省略。若全都正确，提交空对象。每条表达式至多 500 个 ASCII 字符、120 个 AST 节点。
不用 return、注释或赋值。只允许本函数形参、整数、True、False、None、括号、
`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、`and or not`、条件表达式和至少两个位置参数的 min、max。
不得使用 is True 等其他身份比较。

## 公开检查

核对 before 以及修复后下列样例的完整输出。所有合法输入均需满足规范。

```text
(-1, (2, 2, 0, 3, True), (2, 2, 5, 8, True))
-> ((True, 3), (False, 3))
```
