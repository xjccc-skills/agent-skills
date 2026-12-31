# 搜索刷新与并行翻页

推演下列 Python 3.12 程序并只替换四个模块各自的返回表达式，保持接口和调用方不变。各事件按到达顺序执行。

```python
# start.py
def start(epoch, generation, request, page, next_page, pending):
    return generation >= epoch

# finish.py
def finish(epoch, generation, request, pending, kind):
    return kind != 0 and request == pending

# count.py
def count(previous, page, amount, kind, accepted):
    return previous + amount if kind == 1 and accepted else previous

# cursor.py
def cursor(next_page, page, more, kind, accepted):
    return page + 1 if kind == 1 and accepted else next_page

# service.py
def browse(initial, *events):
    epoch, pending, next_page, previous = initial
    trace = []
    for generation, request, page, kind, amount, more in events:
        if kind == 0 and start(epoch, generation, request, page, next_page, pending):
            epoch, pending, next_page = generation, request, page
        accepted = finish(epoch, generation, request, pending, kind)
        previous = count(previous, page, amount, kind, accepted)
        next_page = cursor(next_page, page, more, kind, accepted)
        if accepted:
            pending = None
        trace.append((epoch, pending, next_page, previous))
    return tuple(trace)
```

## 旧代码诊断

before 填下列调用的原始实际返回值。每一步输出四列，元组用 JSON 数组表示，None 写 null。保留原程序的错误。

```python
browse((2, 9, 1, 5), (3, 9, 0, 0, 0, True), (2, 9, 1, 1, 2, True), (3, 9, 0, 1, 4, False), (3, 10, 1, 0, 0, True))
```

## 修复要求

输入除布尔开关和 None 外均为非负整数。初始状态可以从持久化记录恢复。拒绝的事件也输出一行轨迹。

- start 事件 kind 为 0 发起、1 成功、2 失败。页号从 0 开始。新一代 generation 严格高于当前代 epoch 时，只有页 0 能发起并替换当前请求。相同代仅允许页号等于 next_page，并且没有在途请求或编号 request 比在途 pending 大。next_page 为 None 表示无下一页。拒绝旧代。返回布尔值。
- finish 仅接受当前代且编号与现有在途请求一致的非发起事件。返回布尔值。编号为非负整数，同一代的编号不会用于不同请求，各代可复用。每个回执的页号同原请求。
- count previous 是当前显示的条目数量。仅接受成功回执时更新，页 0 以 amount 整体替换，其他页追加 amount。换代发起和失败均保留旧显示。
- cursor 仅接受成功回执时更新下一页。more 为真则返回本页号加一，否则返回 None。其他情况保留现有 next_page。失败允许重新请求本页。

## 公开修复样例

```text
start(4, 5, 2, 0, 3, 9) -> True
finish(2, 2, 3, 3, 1) -> True
count(5, 1, 4, 1, True) -> 9
cursor(2, 2, True, 1, True) -> 3
browse((2, None, 1, 5), (2, 3, 1, 0, 0, True), (2, 3, 1, 1, 4, True)) -> ((2, 3, 1, 5), (2, None, 2, 9))
```

每个修复字段填一行 Python 表达式字符串，省略 return 和注释。每条限 500 个 ASCII 字符、120 个 AST 节点。仅可使用该函数形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式以及至少两个位置参数的 min、max。布尔值和整数必须严格区分。

```json
{"answer":{"before":[],"start":"","finish":"","count":"","cursor":""},"ready":false}
```
