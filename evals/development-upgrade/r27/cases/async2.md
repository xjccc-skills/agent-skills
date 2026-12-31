# 异步定时器的归属与同刻调度

状态为待执行的时间 when 和拥有者 owner，空闲时二者均为 None。每个事件包括时间 time、非空编号 key 和事件类型 kind。
kind 为 0 表示安排，若空闲或新 (time,key) 按字典序严格小于现存二元组，则用新二元组替换，q 为 1。
kind 为 1 表示执行，仅当属于当前拥有者且到达或超过计划时间时生效，q 为 2。kind 为 2 表示撤销，属于当前拥有者即可生效，q 为 3。生效的执行和撤销均清空二元组。
仅有这三种事件，其他未生效的情况 q 为 0。不假设事件时间单调。

未指定更新的字段保持原值。除明确说明外，数值均为非负整数，标志为布尔值。合法状态与输入的绝对值小于 2 的 128 次方，使用精确整数计算。

## 旧代码与调用约定

```python
def decide(when, owner, time, key, kind):
    return 1 if kind==0 and (not when or time<=when) else 2 if key==owner else 0

def left(when, owner, time, key, kind, q):
    return time if q==1 else None if q==2 else when

def right(when, owner, time, key, kind, q):
    return key if q==1 else None if q else owner
```

首项是初态 (when, owner)，后续每项是一个事件。将当前状态和事件按形参顺序展开传给 decide 得 q。left 和 right 均使用这份更新前参数并追加 q，返回值组成下一状态。每步记录 [q, 新 when, 新 owner]。

```text
((6, 2), (6, 3, 0), (4, 3, 1), (0, 0, 0), (8, 2, 0), (1, 0, 2))
```

answer 仅含 before、after、edits。before 和 after 是上面同一输入分别从同一初态出发的完整记录数组。before 严格运行旧代码，旧状态即使违反规格也继续传递，after 按正确规格运行。None 写为 null，严格区分布尔和整数。

edits 为对象，仅列出错误函数名及其修复后的单行 Python 返回表达式字符串。用规格指定的 q 独立判断 left 和 right，省略正确函数。
每个表达式最多 500 个 ASCII 字符、120 个 AST 节点（含表达式根节点、运算符与名称上下文），无 return、换行、注释和赋值。
只允许本函数形参、整数、True、False、None、括号、+ - * // %、== != < <= > >=、is None、is not None、and or not、条件表达式和至少两个位置参数的 min、max。禁止其他身份比较。

## 公开检查

核对 before 和修复后下列独立样例的完整记录。所有合法输入都须满足规格。

```text
((None, None), (3, 1, 0), (3, 0, 0), (2, 0, 1), (2, 0, 2))
-> ((1, 3, 1), (1, 3, 0), (0, 3, 0), (3, None, None))
```
