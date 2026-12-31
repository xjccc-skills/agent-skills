# 地图切块的单槽乱序恢复

修复异步接收。状态为连续收到的最大序号 cursor 和唯一暂存槽 held。暂存为空是 None，否则必为 cursor 加 2。事件依次为序号 pos、是否有效 valid 和是否重置 reset。

- 仅有效事件可以生效。有效重置优先，q 为 3，游标直接设为 pos（允许回退）并清槽。
- 有效普通事件恰为下一个序号时 q 为 1。推进到该序号并立即合并已有暂存项，游标到达合并后的末尾，清槽。
- 有效普通事件恰好跳过一个序号且槽空时 q 为 2，仅暂存 pos。
- 其他事件包括重复事件一律忽略，q 为 0，两个字段均不变。

## 旧代码与调用约定

```python
def decide(cursor, held, pos, valid, reset):
    return 3 if reset else 1 if valid and pos>cursor else 0

def left(cursor, held, pos, valid, reset, q):
    return pos if q else cursor

def right(cursor, held, pos, valid, reset, q):
    return held
```

除明确说明外，数值是非负整数，标志为布尔值。输入第一项是 (cursor, held) 初始状态，其余各项为事件。
将当前状态与事件展开传给 decide 得到 q。left 和 right 都用同一份更新前的参数，末尾追加 q。
它们的返回值依次组成新状态。每次记录 [q, 新 cursor, 新 held]，包括忽略或拒绝的事件。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((0, None), (2, True, False), (1, True, False), (0, False, True))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((0, None), (1, True, False), (0, True, True))
-> ((1, 1, None), (3, 0, None))
```
