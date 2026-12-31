# 乱序分片和批量确认

修复以下四个文件中各自的返回表达式，保留调用方和函数签名。

```python
# window.py
def slot(session, sender, expected, index, total):
    return index - expected if session == sender else None

# reader.py
def consume(expected, buffered, offset, ok):
    return expected + 1 if ok and offset == 0 else expected

# buffer.py
def retain(buffered, offset, ok):
    return ok and offset == 1

# ack.py
def notify(before, after, step, total):
    return after if after % step == 0 else None
```

接收器只允许一个分片提前到达。当前流编号为 session，总片数 total 非负，分片从 0 编号。expected 是尚未连续收到的第一个编号，也等于已连续收齐的片数，收齐后等于 total。布尔标记 buffered 表示已经缓存了 expected + 1 号分片。初始状态合法。布尔值 ok 表示校验是否成功。以每次到达后的连续片数、缓存标记和本次确认值为准。

- slot 判断分片位置。发送方 sender 须与流编号相同，且 index 在合法编号内。恰好为 expected 返回整数 0，紧随其后返回整数 1。其余返回 None。
- consume 返回处理后的连续片数。只有校验成功且正好补上当前缺口时才推进。此时若已缓存下一片，须将它一并消耗。
- retain 返回处理后的布尔缓存标记。校验通过的提前分片放入缓存，重复到达只占一个位置。补上当前缺口后清空缓存。校验失败或位置无效均保留原缓存。
- notify 返回本次应确认的连续片数 after。只有从 before 向前推进且期间跨过或到达新的 step 整数倍，或本次刚刚收齐全部分片时才要确认。step 为正。其余返回 None。

```python
# service.py
def receive(stream, *packets):
    session, total, step, expected, buffered = stream
    trace = []
    for sender, index, ok in packets:
        offset = slot(session, sender, expected, index, total)
        after = consume(expected, buffered, offset, ok)
        buffered = retain(buffered, offset, ok)
        ack = notify(expected, after, step, total)
        expected = after
        trace.append((expected, buffered, ack))
    return tuple(trace)
```

## 公开样例

```text
slot(2, 2, 3, 4, 6) -> 1
slot(2, 2, 3, 5, 6) -> None
consume(3, True, 0, True) -> 5
consume(3, False, 1, True) -> 3
retain(False, 1, True) -> True
retain(True, 0, True) -> False
notify(3, 5, 4, 7) -> 5
notify(2, 3, 4, 7) -> None
receive((2, 6, 3, 1, False), (2, 2, True), (2, 1, True)) -> ((1, True, None), (3, False, 3))
```

每个字段填一条 Python 3.12 表达式字符串，每条一行，限 500 个 ASCII 字符、120 个 AST 节点。只允许本函数的形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式和至少两个位置参数的 min、max。省略 return，不写注释。除明确标出的布尔值和 None，输入和正确返回均为 64 位范围内的整数，类型必须一致。

```json
{"answer":{"slot":"","consume":"","retain":"","notify":""},"ready":false}
```
