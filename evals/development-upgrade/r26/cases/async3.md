# 双通道并发授权回放

状态是轮次 epoch 与 votes。两个通道分别以 1 和 2 标识，votes 是已授权通道编号之和。事件包括轮次 version、通道 bit（1 或 2）和是否授权 grant。

- 更高轮次的事件使 q 为 3，更新轮次并清除旧授权，随后仅当 grant 为真时授予该通道权限。
- 同轮次新增授权时 q 为 1，撤销已有授权时 q 为 2，相应更新该通道权限。
- 更旧轮次或同轮次重复操作时 q 为 0。

未指定变更的字段均保持原值，即使拒绝更新也照常输出 q。除明确说明外，数值是非负整数，标志为布尔值。输入和合法状态的绝对值小于 2 的 128 次方，精确计算，禁止截断溢出。

## 旧代码与调用约定

```python
def decide(epoch, votes, version, bit, grant):
    return 3 if version!=epoch else 1 if grant else 2

def left(epoch, votes, version, bit, grant, q):
    return version if q==3 else epoch

def right(epoch, votes, version, bit, grant, q):
    return votes+bit if q==1 else votes-bit if q==2 else bit if q==3 else votes
```

输入第一项为初始状态 (epoch, votes)，其余各项为事件。每次按形参顺序将当前状态与事件展开传给 decide 得到 q。
left 与 right 均使用同一份更新前参数并追加 q。两者的返回值依次组成新状态。每次都记录 [q, 新 epoch, 新 votes]。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((4, 1), (4, 1, True), (3, 2, False), (6, 1, False))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((3, 0), (3, 2, True), (3, 2, True), (5, 1, False))
-> ((1, 3, 2), (0, 3, 2), (3, 5, 0))
```
