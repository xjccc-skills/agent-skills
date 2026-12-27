# 档案扫描的重复批次

在 SQLite 中迁移旧数据，检查升级及中断恢复。源表 src(id INTEGER PRIMARY KEY, k INTEGER NOT NULL, t INTEGER NOT NULL, v INTEGER) 只读，id 是正整数，t 可重复，id 与时间先后无关。目标表 dst(id INTEGER PRIMARY KEY, v INTEGER) 可能有旧内容。初始 user_version 为 0。所有运算都在有符号 64 位整数范围内。

保留所有 id。每行输出在同一档案柜 k 内，拥有同一印章 v 且早于本批次 t 的不同批次总数。两个 NULL 印章视为相同。相同批次中的其他行不计入，某一历史批次有多条匹配时只数一次。

本批 src 按 (id,k,t,v) 给出，None 表示 SQL NULL。

```text
[(1, 1, 4, None), (2, 1, 3, None), (3, 1, 4, None), (4, 2, 6, None), (5, 1, 6, None), (6, 1, 6, 0), (7, 1, 7, 0), (8, 1, 8, 0)]
```

迁移按顺序执行三步。第一步清空 dst，第二步将以下一种查询的全部结果插入 dst，第三步写入 PRAGMA user_version=1。旧版使用查询 A。

```sql
-- A
SELECT id,(SELECT COUNT(*) FROM src WHERE k=x.k AND v=x.v AND t<x.t) FROM src x;

-- B
SELECT id,(SELECT COUNT(*) FROM src WHERE k=x.k AND v IS x.v AND t<x.t) FROM src x;

-- C
SELECT id,(SELECT COUNT(DISTINCT t) FROM src WHERE k=x.k AND v IS x.v AND t<x.t) FROM src x;

-- D
SELECT id,(SELECT COUNT(DISTINCT t) FROM src WHERE k=x.k AND v=x.v AND t<x.t) FROM src x;
```

选择一个连续事务窗口，窗口前后自动提交。在窗口的首步之前 BEGIN，末步成功后立刻 COMMIT，含两端。P 为步骤 2 到 2、Q 为步骤 1 到 3、R 为步骤 2 到 3、S 为步骤 1 到 2。若在步骤之间断电，未提交的写入全部回滚。恢复时只允许完整旧状态或完整新状态。相同源表上完整执行两轮也要正确。

answer 恰含以下字段。公开检查核对 before 及所选查询在本批正常运行的结果。

- before 填旧版正常完成后的 dst，after 填符合迁移规格的 dst。均按 id 升序填 [id,值] 的数组，NULL 写 null。
- query 填适用于所有合法源表的查询代号字符串，window 填符合恢复要求的窗口代号字符串。
