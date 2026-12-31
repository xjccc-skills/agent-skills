# 配色台历史读数的补录

修复 SQLite 旧数据迁移和中断恢复。每组 k 独立处理。同一台设备内按 (t,id) 升序，填入本行之前最近一个非 NULL 的 v，没有则填 NULL。读数为 0 或负数仍然有效，当前行不能作为自己的前值。

源表 src(id INTEGER PRIMARY KEY, k INTEGER, t INTEGER, v INTEGER) 只读，id、k 为正整数，k 可以跳号，t 为整数，v 为整数或 NULL。数值运算不溢出。样例按 (id,k,t,v) 给出，None 为 SQL NULL。

```text
[(1, 2, 7, 3), (2, 5, 9, None), (3, 2, 7, None), (4, 2, 1, 4), (5, 5, 2, 0), (6, 5, 5, 0), (7, 2, 9, 4), (8, 5, 6, -1)]
```

目标表 dst(id INTEGER,v INTEGER) 初始为空，无唯一约束。每轮启动读取一次进度 last（初值 0），只处理 k > last 的现存组，按 k 升序。每组写入数据时，执行一次以下语句，参数绑定当前 k，将 EXPR 替换为所选候选表达式。旧版用 A。更新进度时将 last 设为当前 k。

```sql
INSERT INTO dst SELECT id,EXPR FROM src x WHERE k=?;

-- A
LAG(v) OVER(ORDER BY t,id)

-- B
(SELECT v FROM src WHERE k=x.k AND t<x.t AND v IS NOT NULL ORDER BY t DESC,id DESC LIMIT 1)

-- C
(SELECT v FROM src WHERE k=x.k AND (t,id)<(x.t,x.id) AND v IS NOT NULL ORDER BY t DESC,id DESC LIMIT 1)

-- D
MAX(v) OVER(ORDER BY t,id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
```

计划如下。任意两条写语句之间均可能中断，未提交事务自动回滚。恢复后沿用同一计划，源表不变。须支持任意合法输入和重复启动，最后每个源 id 在 dst 里恰有一条正确记录。

- P 先更新进度、再写入数据，各自自动提交。
- Q 先写入数据、再更新进度，各自自动提交。
- R 先写入数据、再更新进度，同一事务内一次提交。

answer 恰含四个字段。公开检查核对 before 和所选方案在样例上正常完成后的结果。

- before 与 after 分别为旧版不中断运行一次的结果和满足规格的结果，按 id 升序提交 [id,值] 的数组，缺值填 null。
- query 为表达式代号字符串，plan 为每组的事务计划代号字符串。
