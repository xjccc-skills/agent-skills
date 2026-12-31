# 双人确认后的输出解锁

state 表示已收到的确认，0 为无人确认，1 表示只有甲，2 表示只有乙，3 表示双方已确认且终态不可逆。role 为 1 或 2。epoch 是当前批次编号，batch 是回执编号，均为非负整数。grant 为真表示确认，为假表示撤回。

- admit 返回严格布尔值。只接受当前批次、未终结、确实改变该角色确认状态的事件。重复确认和无效撤回均不算接受。
- post 根据 accepted 更新状态。接受确认只增加此角色，接受撤回只清除此角色。不得清除另一个人的确认。已解锁不能回退。

## 旧代码和不可改的调用规则

```python
def admit(state, epoch, batch, role, grant):
    return epoch == batch and state != role

def post(state, epoch, batch, role, grant, accepted):
    return role if grant and accepted else 0
```

输入的第一项是初始 state，其余各项为事件元组。每次用当前状态与本条事件依次展开调用 admit，再用同样参数并在末尾追加刚才的返回值调用 post。用 post 返回值更新状态。每次都记录 [admit 返回值, post 返回值]，包括未接受的事件。
除明确标注的布尔值和 None 外，数值均为整数。

## 交卷

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整输出数组，保留旧行为。
Python 元组写成 JSON 数组，None 写 null，布尔值与整数严格区分。

```text
(0, (7, 7, 1, True), (7, 7, 2, True), (7, 6, 2, False))
```

edits 是对象，只为有错的函数填写函数名及修复后的一行 Python 返回表达式字符串，不改变接口。
正确函数必须省略。若全都正确，提交空对象。每条表达式至多 500 个 ASCII 字符、120 个 AST 节点。
不用 return、注释或赋值。只允许本函数形参、整数、True、False、None、括号、
`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、`and or not`、条件表达式和至少两个位置参数的 min、max。
不得使用 is True 等其他身份比较。

## 公开检查

核对 before 以及修复后下列样例的完整输出。所有合法输入均需满足规范。

```text
(0, (2, 2, 2, True), (2, 2, 2, False))
-> ((True, 2), (True, 0))
```
