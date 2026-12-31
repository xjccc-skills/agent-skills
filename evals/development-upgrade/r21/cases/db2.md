# 历史账本续传

旧系统把历史调整逐条迁移到 SQLite。每条记录为 [行号, 租户, 事件号, 增量]。行号全局递增、有缺口。同租户同事件号可能重复，内容一致，各租户的事件号独立。余额起始均为 10，唯一进度 pos 起始为 0，回执表为空。允许负数和零增量。

旧版只有两步，各自自动提交，按行号读 pos 之后的记录。

```sql
UPDATE balance SET total=total+:delta WHERE t=:tenant;
UPDATE progress SET pos=:row;
```

只输入 [1,"A","x",2]，第一步已提交就断电，重启后旧版跑到结束。before 填最终 [A 的余额, pos]。

改造后仍逐行处理，任一步后都可能断电。关连接会丢弃未提交事务。重启仍从 pos 之后继续。每个事件只记一次账，重复行也要推进 pos。任一时刻重新打开数据库，应只能看到按行完整处理的前缀，余额、回执与进度必须对应。回执表的唯一键由 identity 决定。

- identity 选 event（事件号）、tenant_event（租户和事件号）或 row（行号）。
- steps 是五个动作的执行顺序，各出现一次。open 开启事务，close 提交事务，mark 把 pos 改为本行行号，reserve 执行 INSERT OR IGNORE 写回执，apply 根据 guard 决定是否执行余额增量。事务外每条语句自动提交。
- guard 选 inserted（本行 reserve 曾实际插入，未执行则为假）、changed（SQLite changes() 为 1，反映本连接最近一次写语句的影响行数，初值 0）、exists（执行到这里时回执已存在）或 always（无条件更新）。

```json
{"answer":{"before":[],"steps":[],"identity":"","guard":""},"ready":false}
```
