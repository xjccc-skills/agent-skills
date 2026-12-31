# 保留工单的换表

SQLite 初始 user_version 为 1，外键开关为 ON。工单引用负责人。旧迁移在下列样本上报告成功，但有人反馈数据消失。

```sql
CREATE TABLE owner(id INTEGER PRIMARY KEY,code TEXT);
CREATE TABLE ticket(id INTEGER PRIMARY KEY,p REFERENCES owner(id) ON DELETE CASCADE);
INSERT INTO owner VALUES(4,'ABC');
INSERT INTO ticket VALUES(7,4);

BEGIN;
PRAGMA foreign_keys=OFF;
CREATE TABLE fresh(id INTEGER PRIMARY KEY,code TEXT NOT NULL);
INSERT INTO fresh SELECT id,lower(code) FROM owner;
DROP TABLE owner;
ALTER TABLE fresh RENAME TO owner;
CREATE UNIQUE INDEX code_key ON owner(code);
PRAGMA foreign_key_check;
PRAGMA user_version=2;
COMMIT;
PRAGMA foreign_keys=ON;
```

事务中切换 foreign_keys 不生效。启用外键时 DROP TABLE 会触发隐式删除和关联级联操作。before 填旧脚本执行后 [剩余工单数, 本次 foreign_key_check 返回的行数]。

新脚本必须保留全部工单和负责人 id，code 是 ASCII 文本，须统一小写、不得为 NULL 且唯一，版本升至 2。还要处理历史孤儿工单、转换后重名和事务内异常。失败时恢复原表、数据、版本和连接状态。成功或失败都必须开启外键且不遗留事务。不考虑并发写或提交后异常。

steps 填迁移语句的动作名，按新执行顺序各写一次。按上面旧脚本从 BEGIN 开始的顺序，动作名依次为 begin、off、build、copy、drop、rename、index、check、stamp、commit、on。check 有返回行就按失败处理。事务外写入自动提交。

failure 选首个异常后的清理顺序。rollback_on 为回滚再启用外键，on_rollback 为启用外键再回滚，rollback 只回滚，commit_on 为提交再启用外键。清理中没有活跃事务时回滚或提交无效果。

```json
{"answer":{"before":[],"steps":[],"failure":""},"ready":false}
```
