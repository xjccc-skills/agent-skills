# 超领耗材的扣款差额

审查 Python 3 函数。每行是列表 [单价, 实领件数, 上限]，各行均为独立对象。上限为 None 时无限制，0 表示一件都不能领。返回所有行超额部分的总价，未超额的行贡献零。输入在每次调用前重新构造，调用方只观察返回值，调用后不再使用输入。

下列是候选代码，A 到 F 的注释分别给出该行的原版写法。语义只需在表中六个样本上判定。

```python
def excess(rows):
    saved = [*rows]                            # A 原 saved = [r[:] for r in rows]
    work = list(rows)                          # B 原 work = [r.copy() for r in rows]
    for r in work:
        if r[2] not in (None, 0):              # C 原 if r[2]:
            r[1] = min(r[2], r[1])             # D 原 r[1] = min(r[1], r[2])
    def bill(items):
        return sum(p*n for p,n,c in items if p) # E 原 return sum(p*n for p,n,c in items)
    return max(0, bill(saved) - bill(work))     # F 原 return bill(saved) - bill(work)
```

| 样本 | rows |
|---|---|
| 1 | `[[3,4,0],[5,6,3]]` |
| 2 | `[[2,5,2],[5,1,None],[0,9,0]]` |
| 3 | `[[0,9,3],[8,3,3]]` |
| 4 | `[[1,5,3],[2,1,2],[2,9,2]]` |
| 5 | `[[6,0,0],[9,4,None],[4,2,1]]` |
| 6 | `[[8,1,0],[7,1,0]]` |

额外核对联动的两处是 A 与 B。

answer 只含以下字段。每次从相同的初始输入重新开始。

- before 按样本顺序写六个整数，表示全部恢复为原版时的实际返回值。
- history 填原版已违反规格的全部样本号。
- findings 只列新增回归。每次仅应用一处改动，若存在原版符合规格、单改后不符合的样本，填入该字母及任意一组整数证据 [样本号, 原版实际值, 单改实际值, 规格值]。其余字母省略。没有新增回归填空对象。
- joint 仅应用指定两处改动，填原版与两次单改各自均符合规格、两处同时改动却违反规格的全部样本号。history 和 joint 均为不重复的整数数组，顺序不限，无符合项填空数组。

```json
{"answer":{"before":[0,0,0,0,0,0],"history":[],"findings":{},"joint":[]},"ready":false}
```
