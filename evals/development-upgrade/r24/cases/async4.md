# 地图标注的迟到修订

异步消息可能乱序到达。state 是已发布标记的排序码，为 None 表示尚未发布。消息包含版本号 revision、来源等级 rank（0 最弱，1 次之，2 最强）、是否通过验证 verified 和是否已撤销该来源 revoked。版本号为非负整数，两开关为布尔值。

- admit 仅处理通过验证且未被撤销的消息。优先采用更高版本，不考虑此前的来源等级；同版本只接受更高等级，不重复发布相同等级。返回严格布尔值。
- post 若 accepted 为真，用 revision 乘以 3 再加 rank 作为新排序码。未接受时保留原值。排序码 0 也是一份已发布标记。

## 旧代码和不可改的调用规则

```python
def admit(state, revision, rank, verified, revoked):
    return verified and (not state or revision >= state//3)

def post(state, revision, rank, verified, revoked, accepted):
    return revision*3+rank if accepted else state
```

输入的第一项是初始 state，其余各项为事件元组。每次用当前状态与本条事件依次展开调用 admit，再用同样参数并在末尾追加刚才的返回值调用 post。用 post 返回值更新状态。每次都记录 [admit 返回值, post 返回值]，包括未接受的事件。
除明确标注的布尔值和 None 外，数值均为整数。

## 交卷

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整输出数组，保留旧行为。
Python 元组写成 JSON 数组，None 写 null，布尔值与整数严格区分。

```text
(None, (0, 0, True, False), (0, 0, True, True), (2, 1, True, False), (2, 0, True, False))
```

edits 是对象，只为有错的函数填写函数名及修复后的一行 Python 返回表达式字符串，不改变接口。
正确函数必须省略。若全都正确，提交空对象。每条表达式至多 500 个 ASCII 字符、120 个 AST 节点。
不用 return、注释或赋值。只允许本函数形参、整数、True、False、None、括号、
`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、`and or not`、条件表达式和至少两个位置参数的 min、max。
不得使用 is True 等其他身份比较。

## 公开检查

核对 before 以及修复后下列样例的完整输出。所有合法输入均需满足规范。

```text
(2, (1, 0, True, False), (0, 2, True, False))
-> ((True, 3), (False, 3))
```
