# 快照换代

把 SQLite 事件表 log 迁移成可随时重建的 live 表。log 各列依次为唯一递增整数 id、文本租户 t、文本键 k、整数修订号 rev 和内容 v。仅 v 可为 NULL。事件可能迟到。同一租户同一键取最大修订号，同版本取最后写入。胜出事件的 v 为 NULL 时不再发布这个键。live 存 (t,k,id)，主键为 (t,k)。源表不变，目标可能已有旧快照。成功后彻底替换，写完但提交前中断时必须保留原快照。

旧版诊断仅使用以下六条事件和旧版查询。新版须适用于任意符合上述约束的事件表。

```sql
INSERT INTO log VALUES
 (1,'A','p',3,'x'), (2,'B','p',1,'b'), (3,'A','p',3,'y'),
 (4,'A','q',1,'z'), (5,'A','q',2,NULL), (6,'A','p',2,'w');

SELECT t,k,id FROM (
  SELECT *,row_number() OVER(PARTITION BY k ORDER BY id DESC) AS pos
  FROM log WHERE v IS NOT NULL
) WHERE pos=1 ORDER BY id;
```

before 填旧查询实际返回的 id 数组，保持返回顺序。再为新版各选一个选项，不写 SQL。

- group 决定分区。key 只用 k，tenant 只用 t，tenant_key 同时用两列。
- winner 决定分区胜者。id 按 id 降序，revision_id 按 rev 和 id 双降序，revision_first 按 rev 降序再按 id 升序，anti_join 保留不存在更大 (rev,id) 的行，按两列字典序比较。
- tombstones 决定排除 NULL 的时机。before 先过滤再选胜者，after 先选胜者再过滤，retain 不过滤。
- publish 决定写法。append 在事务内 INSERT，replace 在事务内逐行 REPLACE，reset 在同一事务中清空并插入，outside 先独立提交清空操作再开事务插入。

```json
{"answer":{"before":[],"group":"","winner":"","tombstones":"","publish":""},"ready":false}
```
