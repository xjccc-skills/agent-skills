# 任务租约过期后的旧写入

推演下列 Python 3.12 程序并只替换四个模块各自的返回表达式，保持接口和调用方不变。各事件按到达顺序执行。

```python
# active.py
def active(owner, end, now):
    return owner is not None and now <= end

# permit.py
def permit(live, owner, fence, sender, token, event):
    return (event == 0 and token >= fence) or (live and owner == sender)

# expiry.py
def expiry(old, now, ttl, event, ok):
    return None if ok and event >= 2 else now + ttl if ok else old

# commit.py
def commit(saved, proposal, event, ok):
    return proposal or saved if ok else saved

# service.py
def leases(initial, *events):
    owner, fence, end, saved = initial
    trace = []
    for now, event, sender, token, ttl, proposal in events:
        live = active(owner, end, now)
        ok = permit(live, owner, fence, sender, token, event)
        end = expiry(end, now, ttl, event, ok)
        saved = commit(saved, proposal, event, ok)
        if ok and event == 0:
            owner, fence = sender, token
        if ok and event >= 2:
            owner = None
        trace.append((owner, fence, end, saved))
    return tuple(trace)
```

## 旧代码诊断

before 填下列调用的原始实际返回值。每一步输出四列，元组用 JSON 数组表示，None 写 null。保留原程序的错误。

```python
leases((2, 5, 7, 9), (6, 1, 2, 5, 4, 8), (7, 0, 3, 6, 8, 7), (8, 2, 2, 5, 0, 0), (8, 3, 3, 6, 0, 6))
```

## 修复要求

输入除布尔开关和 None 外均为非负整数。初始状态可以从持久化记录恢复。拒绝的事件也输出一行轨迹。

- active 有持有人且当前时刻 now 严格早于截止 end，租约才有效。无人持有时 owner 和 end 均为 None。编号 0 有效。时间非递减。到期本身不清除记录。返回布尔值。
- permit 0 申请、1 续租、2 提交、3 放弃。申请要求当前无有效租约，且 token 严格大于历史最大令牌 fence。其余事件要求租约有效、sender 等于 owner 且 token 等于 fence。返回布尔值。
- expiry 拒绝事件不改截止。申请成功设为 now 加正整数 ttl，续租成功时也按此候选值但不得缩短原租约。提交或放弃成功清空截止和持有人，保留 fence。
- commit 仅成功提交时更新 saved 为 proposal，0 为有效值。过期、放弃和其他事件保留原记录。

## 公开修复样例

```text
active(5, 8, 6) -> True
permit(False, None, 3, 7, 4, 0) -> True
permit(True, 7, 4, 9, 4, 2) -> False
expiry(6, 5, 4, 1, True) -> 9
commit(4, 7, 2, True) -> 7
leases((None, 3, None, 4), (5, 0, 7, 4, 4, 8), (6, 2, 7, 4, 0, 7)) -> ((7, 4, 9, 4), (None, 4, None, 7))
```

每个修复字段填一行 Python 表达式字符串，省略 return 和注释。每条限 500 个 ASCII 字符、120 个 AST 节点。仅可使用该函数形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式以及至少两个位置参数的 min、max。布尔值和整数必须严格区分。

```json
{"answer":{"before":[],"active":"","permit":"","expiry":"","commit":""},"ready":false}
```
