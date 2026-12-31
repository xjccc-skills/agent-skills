# 导出任务的重试与迟到回调

修复以下四个文件中各自的返回表达式，保留调用方和函数签名。

```python
# attempt.py
def admit(active, incoming, closed, kind):
    return incoming >= active and not closed

# bar.py
def progress(old, reported, kind, accepted):
    return reported or old

# lifecycle.py
def status(previous, kind, accepted):
    return kind if accepted else previous

# download.py
def artifact(previous, result, kind, accepted):
    return result or previous
```

同一份报表可重开任务。每次启动分配更大的非负代号，事件按到达顺序处理。事件 kind 为 0 启动、1 进度、2 成功、3 失败、4 取消。状态码为 0 运行中，终态与相应事件同码。accepted 和 closed 是布尔值。每个事件都记录处理后的代号、状态、百分比和下载编号。

- admit 返回是否接受事件。只有代号 incoming 严格大于 active 的启动能开新一轮，可打断运行中的旧任务，也可从终态重开。其余类型仅在代号相同且当前未结束时接受。
- progress 返回新的进度百分比。接受启动时归零，接受成功时为 100。接受进度时采用不低于旧值、不高于 99 的报告值 reported，缺失 None 保留旧值。运行中的旧值在 0 到 99 之间。其他情况不变。
- status 返回新的状态码。仅接受启动时重置到运行中，接受成功、失败或取消时进入相应终态。其余保持原状态。
- artifact 返回下载编号。接受启动清空为 None，接受成功使用结果 result（非负编号，0 有效），其他情况一律保留原编号。非成功事件也可能携带旧编号或 None。

```python
# service.py
def exports(state, *events):
    active, previous, percent, link = state
    trace = []
    for incoming, kind, reported, result in events:
        accepted = admit(active, incoming, previous != 0, kind)
        if accepted:
            active = incoming
        percent = progress(percent, reported, kind, accepted)
        previous = status(previous, kind, accepted)
        link = artifact(link, result, kind, accepted)
        trace.append((active, previous, percent, link))
    return tuple(trace)
```

## 公开样例

```text
admit(2, 1, False, 2) -> False
admit(2, 3, True, 0) -> True
progress(50, 20, 1, True) -> 50
progress(50, 110, 1, True) -> 99
status(0, 2, True) -> 2
status(0, 3, True) -> 3
artifact(5, None, 0, True) -> None
artifact(None, 8, 2, True) -> 8
exports((2, 0, 50, None), (1, 2, None, 3), (2, 2, None, 8)) -> ((2, 0, 50, None), (2, 2, 100, 8))
```

每个字段填一条 Python 3.12 表达式字符串，每条一行，限 500 个 ASCII 字符、120 个 AST 节点。只允许本函数的形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式和至少两个位置参数的 min、max。省略 return，不写注释。除明确标出的布尔值和 None，输入和正确返回均为 64 位范围内的整数，类型必须一致。

```json
{"answer":{"admit":"","progress":"","status":"","artifact":""},"ready":false}
```
