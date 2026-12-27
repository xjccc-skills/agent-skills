# 订阅清单的撤销标记

在 SQLite 中迁移旧数据，检查升级及中断恢复。源表 src(id INTEGER PRIMARY KEY, k INTEGER NOT NULL, t INTEGER NOT NULL, v INTEGER) 只读，id 是正整数，t 可重复，id 与时间先后无关。目标表 dst(id INTEGER PRIMARY KEY, v INTEGER) 可能有旧内容。初始 user_version 为 0。所有运算都在有符号 64 位整数范围内。

按频道 k 折叠，仅考虑 t 最大且同刻 id 最大的那一行。如果它的 v 为 NULL，该频道已经撤销，不输出任何行。否则保留胜出行的 id 和原值，0 有效。

本批 src 按 (id,k,t,v) 给出，None 表示 SQL NULL。

```text
[(1, 1, 7, 3), (2, 1, 7, 0), (3, 2, 3, 7), (4, 1, 6, 5), (5, 2, 4, None), (6, 3, 0, -2)]
```

迁移按顺序执行三步。第一步清空 dst，第二步将以下一种查询的全部结果插入 dst，第三步写入 PRAGMA user_version=1。旧版使用查询 A。

```sql
-- A
SELECT id,v FROM src x WHERE v IS NOT NULL AND t=(SELECT MAX(t) FROM src WHERE k=x.k);

-- B
SELECT id,v FROM src x WHERE v IS NOT NULL AND id=(SELECT MAX(id) FROM src WHERE k=x.k);

-- C
SELECT id,v FROM src x WHERE v IS NOT NULL AND id=(SELECT id FROM src WHERE k=x.k ORDER BY t DESC,id DESC LIMIT 1);

-- D
SELECT id,v FROM src x WHERE v IS NOT NULL AND id=(SELECT id FROM src WHERE k=x.k AND v IS NOT NULL ORDER BY t DESC,id DESC LIMIT 1);
```

选择一个连续事务窗口，窗口前后自动提交。在窗口的首步之前 BEGIN，末步成功后立刻 COMMIT，含两端。P 为步骤 1 到 3、Q 为步骤 1 到 2、R 为步骤 2 到 2、S 为步骤 2 到 3。若在步骤之间断电，未提交的写入全部回滚。恢复时只允许完整旧状态或完整新状态。相同源表上完整执行两轮也要正确。

answer 恰含以下字段。公开检查核对 before 及所选查询在本批正常运行的结果。

- before 填旧版正常完成后的 dst，after 填符合迁移规格的 dst。均按 id 升序填 [id,值] 的数组，NULL 写 null。
- query 填适用于所有合法源表的查询代号字符串，window 填符合恢复要求的窗口代号字符串。
