# 兑奖积分尾数累积

carry 是已累计但不足一个积分的万分点数，在 0 至 9999 之间。每笔消费的基数 units 与万分率 rate 都是非负整数。单笔可发积分上限 cap 可能为 0、正整数或 None（不限）。void 是是否撤销本笔的布尔值。

- quote 将 units × rate 个万分点与原尾数合计，直接取整积分。若已撤销或整积分超过上限，返回 None 拒绝整笔。允许发 0 积分。
- post 根据返回值 q 保留新的尾数。拒绝时连本笔尾数也不累加；接受时扣去已发的整积分，保留剩余万分点。不得将被拒绝的笔数用于日后补发。

## 旧代码和不可改的调用规则

```python
def quote(carry, units, rate, cap, void):
    return None if void else units*rate//10000

def post(carry, units, rate, cap, void, q):
    return carry if not q else (carry+units*rate)%10000
```

输入的第一项是初始 carry，其余各项为事件元组。每次用当前状态与本条事件依次展开调用 quote，再用同样参数并在末尾追加刚才的返回值调用 post。用 post 返回值更新状态。每次都记录 [quote 返回值, post 返回值]，包括未接受的事件。
除明确标注的布尔值和 None 外，数值均为整数。

## 交卷

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整输出数组，保留旧行为。
Python 元组写成 JSON 数组，None 写 null，布尔值与整数严格区分。

```text
(9999, (1, 1, 0, False), (2, 5001, 1, False), (2, 5000, None, True))
```

edits 是对象，只为有错的函数填写函数名及修复后的一行 Python 返回表达式字符串，不改变接口。
正确函数必须省略。若全都正确，提交空对象。每条表达式至多 500 个 ASCII 字符、120 个 AST 节点。
不用 return、注释或赋值。只允许本函数形参、整数、True、False、None、括号、
`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、`and or not`、条件表达式和至少两个位置参数的 min、max。
不得使用 is True 等其他身份比较。

## 公开检查

核对 before 以及修复后下列样例的完整输出。所有合法输入均需满足规范。

```text
(0, (3, 2500, None, False), (1, 2500, 1, False))
-> ((0, 7500), (1, 0))
```
