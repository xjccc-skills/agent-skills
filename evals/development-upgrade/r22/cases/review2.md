# 校园挑战赛选拔

审查 SQLite 窗口查询。表为 `scores(id INTEGER PRIMARY KEY, team TEXT NOT NULL, points INTEGER NOT NULL, note TEXT)`。每队选一名入围者。排除负分和 note 为 'out' 的记录，其余行参与，包括 note 为 NULL 的行。积分较高者优先，同分选 id 小的。无有效记录的队跳过。返回所有入围 id 之和，无人入围应返回 0。

下列是候选查询，A 到 F 的注释分别给出该行的原版写法。每个样本独立建表，语义只需在表中六个样本上判定。

```sql
WITH ranked AS (
  SELECT id,
         DENSE_RANK() OVER (PARTITION BY team ORDER BY points DESC) AS place  -- A 原 ROW_NUMBER() OVER (PARTITION BY team ORDER BY points DESC, id) AS place
  FROM scores
  WHERE note <> 'out'                       -- B 原 WHERE note IS NOT 'out'
    AND points > 0                          -- C 原 AND points >= 0
)
SELECT COALESCE(SUM(id), 0)                  -- D 原 SELECT COALESCE(SUM(id), -1)
FROM ranked
WHERE place <= 2                             -- E 原 WHERE place = 1
  AND id <> 0                                -- F 原 AND id > 0
```

样本按 (id, team, points, note) 列出各行，所有 id 为正整数。

| 样本 | scores |
|---|---|
| 1 | `(2,'a',-1,'ok'), (8,'b',4,'out')` |
| 2 | `(5,'a',2,NULL), (1,'a',2,'ok'), (3,'b',0,NULL)` |
| 3 | `(1,'a',1,'ok'), (2,'a',3,NULL), (4,'a',3,'ok')` |
| 4 | `(4,'a',0,'ok'), (9,'a',0,'ok'), (3,'b',5,'ok')` |
| 5 | `(3,'a',1,NULL), (4,'a',1,NULL), (1,'a',0,'ok')` |
| 6 | `(6,'a',7,'ok'), (1,'a',9,'out'), (2,'b',0,'ok'), (3,'b',1,'ok')` |

额外核对联动的两处是 B 与 C。

answer 只含以下字段。每次从相同的初始输入重新开始。

- before 按样本顺序写六个整数，表示全部恢复为原版时的实际返回值。
- history 填原版已违反规格的全部样本号。
- findings 只列新增回归。每次仅应用一处改动，若存在原版符合规格、单改后不符合的样本，填入该字母及任意一组整数证据 [样本号, 原版实际值, 单改实际值, 规格值]。其余字母省略。没有新增回归填空对象。
- joint 仅应用指定两处改动，填原版与两次单改各自均符合规格、两处同时改动却违反规格的全部样本号。history 和 joint 均为不重复的整数数组，顺序不限，无符合项填空数组。

```json
{"answer":{"before":[0,0,0,0,0,0],"history":[],"findings":{},"joint":[]},"ready":false}
```
