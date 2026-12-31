# 标签机丢失打印回执后的重试

修复异步投递。状态为最近一次尝试号 attempt、阶段 stage（0 待发送、1 发送中、2 结果未知、3 已成功）。事件依次为尝试号 n、类型 kind、权限 authorized。

- 仅阶段 0、类型 0、有权限且 n 严格更大才开始发送，q 为 1，记下 n，阶段改为 1。
- 阶段 1 收到同号的超时（类型 1）才改为阶段 2，q 为 2。
- 阶段 1 或 2 收到同号的最终回执，q 为 3。成功（类型 2）进入阶段 3，明确失败（类型 3）回到阶段 0。保留尝试号。
- 权限只影响开始发送。其他情况包括未知类型一律忽略，q 为 0。未提及的字段不变，成功后不可撤销。

## 旧代码与调用约定

```python
def decide(attempt, stage, n, kind, authorized):
    return 1 if kind==0 and authorized else 3 if n==attempt else 0

def left(attempt, stage, n, kind, authorized, q):
    return n if q else attempt

def right(attempt, stage, n, kind, authorized, q):
    return 1 if q==1 else 3 if q==3 and kind==2 else 0
```

除明确说明外，数值是非负整数，标志为布尔值。输入第一项是 (attempt, stage) 初始状态，其余各项为事件。
将当前状态与事件展开传给 decide 得到 q。left 和 right 都用同一份更新前的参数，末尾追加 q。
它们的返回值依次组成新状态。每次记录 [q, 新 attempt, 新 stage]，包括忽略或拒绝的事件。

answer 仅含 before 和 edits。before 是下列输入在旧代码下的完整记录数组，None 填 null。严格区分布尔值与整数。

```text
((0, 0), (1, 0, True), (1, 1, False), (2, 0, True))
```

edits 是对象，键为有错的函数名，值为修复后的单行 Python 返回表达式字符串，无 return、换行、注释和赋值。正确函数必须省略。
按规格给出的 q 单独判断 left 和 right 是否正确。每个表达式最多 500 个 ASCII 字符、120 个 AST 节点。
只允许本函数形参、整数、True、False、None、括号、`+ - * // %`、`== != < <= > >=`、`is None`、`is not None`、
`and or not`、条件表达式和至少两个位置参数的 min、max。禁止 is True 等其他身份比较。

## 公开检查

核对 before 与修复后下列样例的全部记录。所有合法输入都须满足规格。

```text
((2, 0), (3, 0, True), (3, 2, False))
-> ((1, 3, 1), (3, 3, 3))
```
