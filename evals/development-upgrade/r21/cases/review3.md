# 访客积分汇总

审查 SQLite 查询。users(id, name, enabled) 和 visits(id, uid, pts, void) 的 id 均为整数主键。name 为文本，可重名。enabled 为 0 或 1，uid 必须是一个用户 id，pts 为 1 至 100 的整数，void 为 0、1 或 NULL。两表各不超过 1000 行。

汇总所有启用用户的积分。访问记录只在 void 为 1 时作废。每个用户按 id 独立核算，每条有效访问按 pts 累加，没有有效访问的用户得 1 分。没有启用用户时返回 0。

候选查询中注释给出对应位置的原片段。

```sql
SELECT IFNULL(SUM(due), 0) FROM (              -- A 原 COALESCE(SUM(due), 0)
  SELECT CASE WHEN COUNT(*) = 0                -- B 原 COUNT(v.id) = 0
              THEN 1 ELSE SUM(DISTINCT v.pts)  -- C 原 SUM(v.pts)
         END AS due
  FROM users u LEFT JOIN visits v
    ON u.id = v.uid AND v.void <> 1            -- D 原 COALESCE(v.void, 0) = 0
  WHERE u.enabled                              -- E 原 u.enabled = 1
  GROUP BY u.name                              -- F 原 u.id
)
```

每份样本单独建库。按列顺序列出所有行，∅ 表示空表。

| 样本 | users | visits |
|---|---|---|
| 1 | (1,'a',1),(2,'a',1) | (1,1,4,0),(2,2,7,1) |
| 2 | (1,'b',1),(2,'c',0) | (1,1,3,0),(2,1,3,0),(3,2,5,0) |
| 3 | (1,'a',1),(2,'a',1) | (1,1,8,NULL),(2,2,8,0) |
| 4 | (1,'d',1),(2,'d',1) | ∅ |
| 5 | (1,'e',0) | (1,1,3,NULL) |
| 6 | (1,'f',1),(2,'g',1) | (1,1,5,NULL),(2,1,5,0),(3,2,1,0) |

answer 只含两个字段。preview 填全部改动同时生效时样本 6 返回的整数。

findings 仅列新增回归。逐处独立判断，每次仅应用一处改动，其余恢复到原版。键填改动字母 A 至 F，值填三个整数组成的数组 [样本号, 原版返回值, 仅此处改动后的返回值]。任选一份能证明该回归的样本。省略其余字母，无新增回归填空对象。

```json
{"answer":{"preview":0,"findings":{}},"ready":false}
```
