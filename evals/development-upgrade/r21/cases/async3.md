# 目录缓存与删除通知

修复以下四个文件中各自的返回表达式，保留调用方和函数签名。

```python
# routing.py
def route(tenant, key, origin, row, deleted):
    return tenant == origin and key == row

# arbitration.py
def wins(match, revision, rank, gone, version, priority, deleted):
    return match and version >= revision and priority >= rank

# payload.py
def field(old, accepted, deleted, patch, value):
    return value or old if accepted else old

# requests.py
def clear(pending, match, token, final):
    return None if final and token == pending else pending
```

一个本地条目同时接收批量删除、推送和请求回执。通知可能乱序。每次记录处理后的版本、优先级、删除标记、字段值及未结束的请求号。删除、部分更新、终结、匹配和接受标记均为布尔值。编号和字段值都可能为 0。

- route 返回通知是否覆盖本条目。租户 tenant 须与来源 origin 相同。行号 row 等于 key 即覆盖。row 为 None 时仅删除通知覆盖该租户全部条目。
- wins 决定通知能否改写内容。仅考虑匹配的通知。先取版本较大的，同版时已删除优先于存活，两者相同时再取优先级较大的，完全相同保留原记录。旧记录是 revision、rank、gone，新通知为 version、priority、deleted。
- field 返回更新后的字段。未接受时保留原值，接受删除时清空为 None。接受存活记录时，部分更新（patch 为真）中的 None 表示保留原值，全量更新中的 None 表示清空，其余都采用新值。
- clear 返回未结束的请求号。匹配本条目且为终结回执（final 为真），并且 token 等于待处理编号 pending 时，清空为 None，即使内容过旧也要结束该请求。其他情形保留原编号。pending 或 token 为 None 表示没有相应编号。

```python
# service.py
def catalog(entry, *notices):
    tenant, key, revision, rank, gone, value, pending = entry
    trace = []
    for origin, row, version, priority, deleted, patch, data, token, final in notices:
        match = route(tenant, key, origin, row, deleted)
        accepted = wins(match, revision, rank, gone, version, priority, deleted)
        value = field(value, accepted, deleted, patch, data)
        pending = clear(pending, match, token, final)
        if accepted:
            revision, rank, gone = version, priority, deleted
        trace.append((revision, rank, gone, value, pending))
    return tuple(trace)
```

## 公开样例

```text
route(4, 0, 4, 0, False) -> True
route(4, 0, 5, None, True) -> False
wins(True, 3, 8, False, 3, 1, True) -> True
wins(True, 3, 8, False, 2, 9, False) -> False
field(2, True, False, True, None) -> 2
field(2, True, True, False, 4) -> None
clear(5, True, 5, True) -> None
clear(5, True, 4, True) -> 5
catalog((1, 4, 3, 1, False, 7, 5), (1, 4, 4, 0, False, False, 8, 6, True), (1, 4, 3, 9, False, False, 9, 5, True)) -> ((4, 0, False, 8, 5), (4, 0, False, 8, None))
```

每个字段填一条 Python 3.12 表达式字符串，每条一行，限 500 个 ASCII 字符、120 个 AST 节点。只允许本函数的形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式和至少两个位置参数的 min、max。省略 return，不写注释。除明确标出的布尔值和 None，输入和正确返回均为 64 位范围内的整数，类型必须一致。

```json
{"answer":{"route":"","wins":"","field":"","clear":""},"ready":false}
```
