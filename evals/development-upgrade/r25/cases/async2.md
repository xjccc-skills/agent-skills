# 备份恢复后的增量清除

修复异步快照恢复。状态为已采用的版本号 sequence 和快照值 snapshot。事件依次为版本 version、值 value、完整性标志 valid 和显式清除标志 erase。快照值和事件值可为任意整数或 None。

只有完整性通过且版本严格更新，才考虑采用该事件。此时若 erase 为真，q 为 2，清除为 None，忽略携带值。否则仅在有值（非 None）时写入该值，q 为 1。上述两种采用均更新版本，值相同也更新。其余事件 q 为 0，两个字段都不变。

## 旧代码与调用约定

```python
def decide(sequence, snapshot, version, value, valid, erase):
    return 1 if valid and version >= sequence and value else 0

def left(sequence, snapshot, version, value, valid, erase, q):
    return version if q else sequence

def right(sequence, snapshot, version, value, valid, erase, q):
    return value if q else snapshot
```

除明确说明外，数值是非负整数，标志为布尔值。输入第一项是 (sequence, snapshot) 初始状态，其余各项为事件。
将当前状态与事件展开传给 decide 得到 q。left 和 right 都用同一份更新前的参数，末尾追加 q。
它们的返回值依次组成新状态。每次记录 [q, 新 sequence, 新 snapshot]，包括忽略或拒绝的事件。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((1, 7), (1, 2, True, False), (2, 0, True, False), (3, 9, True, True))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((1, 5), (2, 7, True, False), (3, 7, False, True))
-> ((1, 2, 7), (0, 2, 7))
```
