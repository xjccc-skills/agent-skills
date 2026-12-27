# 广播站的最近两条留言

审查 Python 3 函数。输入按到达顺序给出 (频道, 序号, 时长)。频道区分大小写。每个频道只保留最大序号的事件，同序号取最先到达者。None 表示删除，删除事件也参与上述比较，不能使更早的留言复活。取各频道胜者中未删除的事件，按序号从大到小选前两条，序号相同按频道字符串升序。时长 0 有效且占一个名额。返回选中留言的时长之和。

下列是候选代码，A 到 F 的注释分别给出该行的原版写法。语义只需在表中六个样本上判定。

```python
def radio(events):
    latest = {}
    for name, seq, length in events:
        key = name.lower()                    # A 原 key = name
        if length is None: continue           # B 原 pass
        if key in latest and seq < latest[key][0]: continue    # C 原 if key in latest and seq <= latest[key][0]: continue
        latest[key] = (seq, length)
    rows = [(seq, key, n) for key, (seq, n) in latest.items() if n]  # D 原 rows = [(seq, key, n) for key, (seq, n) in latest.items() if n is not None]
    rows.sort(key=lambda r: -r[0])            # E 原 rows.sort(key=lambda r: (-r[0], r[1]))
    return sum(r[2] for r in rows[:2])        # F 原 return sum(r[2] for r in rows[0:2])
```

字典保留首次插入的次序，更新键不改变它的位置。列表排序稳定。频道排序时大写字母在小写字母之前。

| 样本 | events |
|---|---|
| 1 | `[('A',6,2),('a',7,3),('b',1,8)]` |
| 2 | `[('x',8,None),('x',4,9),('a',5,3),('z',3,1)]` |
| 3 | `[('a',3,5),('c',3,7),('b',3,0),('a',3,None)]` |
| 4 | `[('q',9,1),('r',8,0),('q',9,4),('w',8,11)]` |
| 5 | `[('y',9,None),('Z',3,7),('a',3,2),('y',9,4)]` |
| 6 | `[('k',8,0),('K',9,None),('m',9,6),('p',7,5)]` |

额外核对联动的两处是 B 与 D。

answer 只含以下字段。每次从相同的初始输入重新开始。

- before 按样本顺序写六个整数，表示全部恢复为原版时的实际返回值。
- history 填原版已违反规格的全部样本号。
- findings 只列新增回归。每次仅应用一处改动，若存在原版符合规格、单改后不符合的样本，填入该字母及任意一组整数证据 [样本号, 原版实际值, 单改实际值, 规格值]。其余字母省略。没有新增回归填空对象。
- joint 仅应用指定两处改动，填原版与两次单改各自均符合规格、两处同时改动却违反规格的全部样本号。history 和 joint 均为不重复的整数数组，顺序不限，无符合项填空数组。

```json
{"answer":{"before":[0,0,0,0,0,0],"history":[],"findings":{},"joint":[]},"ready":false}
```
