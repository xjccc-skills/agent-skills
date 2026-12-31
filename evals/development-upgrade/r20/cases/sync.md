# 离线草稿的回写

编辑器允许自动保存与重试并行。通知可能迟到、重复，或属于已切换的账号、文档、编辑会话。修复下面四个文件各自的返回表达式，调用方保持原样。

```python
# identity.py
def owner(account, draft, epoch, sender, target, session):
    return draft == target

# requests.py
def finish(mine, pending, token, final):
    return None if final else pending

# checkpoint.py
def accept(mine, final, ok, revision, saved, version, seen):
    return ok and version >= seen

# editor.py
def visible(accepted, revision, edited, pending, text, canonical):
    return canonical if accepted else text
```

当前账号、文档、会话依次为 account、draft、epoch。通知携带 sender、target、session。pending 是最新请求号，无待处理请求时为 None。token 是通知的请求号。edited、saved 分别是本地编辑修订号和已确认的修订号，revision 是该次送存的修订号。seen、version 是已知和通知中的服务器版本。text 和 canonical 用整数代表原文和服务器规范化文本。mine、final、ok、accepted 为布尔值，其余字段除上述空值外均为非负整数，0 都有效。

- owner 返回布尔值，仅三项身份全部一致时属于当前会话。
- finish 返回处理后的 pending。只在本会话当前请求收到终态通知时清空，失败也算终态。
- accept 返回布尔值。本会话任何请求的终态成功通知只要服务器版本严格更新，且送存的修订号不低于已确认值，就推进确认记录。其他通知不推进。
- visible 返回一个文本编号。只有此次推进了确认记录、送存的是当前编辑修订且处理后已无待处理请求，才显示规范化文本。否则保留原文。

```python
# inbox.py，按通知到达顺序记录每一步
def sync(state, *notices):
    account, draft, epoch, edited, pending, saved, seen, text = state
    trace = []
    for sender, target, session, token, final, ok, revision, version, canonical in notices:
        mine = owner(account, draft, epoch, sender, target, session)
        pending = finish(mine, pending, token, final)
        accepted = accept(mine, final, ok, revision, saved, version, seen)
        text = visible(accepted, revision, edited, pending, text, canonical)
        if accepted:
            saved, seen = revision, version
        trace.append((pending, saved, seen, text))
    return tuple(trace)
```

## 公开样例

```text
owner(1, 2, 3, 1, 2, 3) -> True
owner(1, 2, 3, 1, 2, 4) -> False
finish(True, 5, 5, True) -> None
finish(True, 5, 4, True) -> 5
accept(True, True, True, 3, 2, 9, 8) -> True
accept(True, True, True, 2, 2, 8, 8) -> False
visible(True, 4, 4, None, 70, 42) -> 42
visible(True, 3, 4, None, 70, 42) -> 70
sync((1, 2, 3, 4, 5, 2, 8, 70), (1, 2, 3, 5, True, True, 4, 9, 42)) -> ((None, 4, 9, 42),)
sync((1, 2, 3, 4, 5, 2, 8, 70), (1, 2, 3, 4, True, True, 3, 9, 41)) -> ((5, 3, 9, 70),)
```

## answer 字段

每个值填一条 Python 3.12 表达式字符串，替换对应函数 return 后的部分。每条一行，限 500 个 ASCII 字符、120 个 AST 节点。验收数据及正确返回的整数均在 64 位范围内。只允许该函数的形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式以及至少两个位置参数的 min 和 max。不要写 return、注释或函数声明。

交卷结构

```json
{"answer": {"owner": "", "finish": "", "accept": "", "visible": ""}, "ready": false}
```
