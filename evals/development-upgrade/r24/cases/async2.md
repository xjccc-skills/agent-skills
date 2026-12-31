# 渲染队列的延后唤醒

state 为当前已预约的唤醒时刻，None 表示任务已结束，0 是有效时刻。每个事件携带本次任务号 job、来信任务号 sender、发起工作时捕获的唤醒时刻 seen、收到事件的时刻 now、延迟 delay 以及事件类别 kind。这些输入均为非负整数。事件按接收顺序排列，now 不递减。

- admit 返回布尔值。只接受未结束且任务号相同的事件。类别 0 是工作失败，要求 seen 等于当前预约且 now 已到该时刻。类别 1 是权威完成，即便对应较早或较晚的预约也接受。类别 2 是本地取消，只要求 seen 等于当前预约，无需等到时间。其他类别忽略。
- post 在 accepted 为真时处理事件。失败重排到 now 加 delay，但至少推迟一个时间单位。完成或取消会永久结束任务。其余情形保留当前预约。

## 旧代码和不可改的调用规则

```python
def admit(state, job, sender, seen, now, delay, kind):
    return state == seen and now >= seen

def post(state, job, sender, seen, now, delay, kind, accepted):
    return now+delay if accepted else state
```

输入的第一项是初始 state，其余各项为事件元组。每次用当前状态与本条事件依次展开调用 admit，再用同样参数并在末尾追加刚才的返回值调用 post。用 post 返回值更新状态。每次都记录 [admit 返回值, post 返回值]，包括未接受的事件。
除明确标注的布尔值和 None 外，数值均为整数。

## 交卷

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整输出数组，保留旧行为。
Python 元组写成 JSON 数组，None 写 null，布尔值与整数严格区分。

```text
(1, (3, 4, 1, 1, 0, 1), (3, 3, 1, 2, 2, 2), (3, 3, 1, 4, 7, 1))
```

edits 是对象，只为有错的函数填写函数名及修复后的一行 Python 返回表达式字符串，不改变接口。
正确函数必须省略。若全都正确，提交空对象。每条表达式至多 500 个 ASCII 字符、120 个 AST 节点。
不用 return、注释或赋值。只允许本函数形参、整数、True、False、None、括号、
`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、`and or not`、条件表达式和至少两个位置参数的 min、max。
不得使用 is True 等其他身份比较。

## 公开检查

核对 before 以及修复后下列样例的完整输出。所有合法输入均需满足规范。

```text
(1, (0, 0, 1, 1, 2, 0), (0, 0, 1, 2, 3, 0))
-> ((True, 3), (False, 3))
```
