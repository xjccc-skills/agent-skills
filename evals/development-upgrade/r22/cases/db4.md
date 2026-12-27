# 维修站的两本流水

SQLite 每张 bill(id,net) 有零到多条收款 charge(k,v,live) 及退款 credit(k,v,live)。k 指向账单，v 为正整数，live 为 1 表示有效，0 表示撤销。id 唯一，各中间和都在整型范围内。旧版按下列查询直接覆盖账单净额。

```sql
INSERT INTO bill VALUES (1,5),(2,0),(3,7);
INSERT INTO charge VALUES (1,10,1),(1,10,1),(1,5,1),(3,9,1);
INSERT INTO credit VALUES (1,2,1),(1,1,1),(2,3,1);

SELECT b.id, coalesce(sum(c.v)-sum(r.v),0)
 FROM bill b LEFT JOIN charge c ON b.id=c.k
 LEFT JOIN credit r ON b.id=r.k GROUP BY b.id ORDER BY b.id;
```

SUM 无非空项时返回 NULL，NULL 参与减法返回 NULL。before 为旧查询第二列按上述顺序的数组。

新版以全部有效收款减全部有效退款覆盖每张账单。相同金额可以出现多次，每笔都算。某一侧没有有效流水时该侧计零。若任何新净额低于 -5，整次修改须失败并回滚。旧净额可任意，不能作为约束依据。所有改动在同一个事务中，出错或提交前中断会回滚。

- total 选 cross 延用两次 LEFT JOIN，unique 在此基础上分别 SUM(DISTINCT v)，separate 按账单分别计算两张流水表的 SUM，union 用 UNION ALL 合并两侧加来源标志后按账单对两侧分别求和，空侧 SUM 仍为 NULL。
- empty 选 side 分别将空侧合计替换为 0 再相减，result 将相减结果为 NULL 时替换成 0。
- visible 选 on 先过滤两张流水表只保留有效行，both 在 on 的基础上只修改两侧都有有效流水的账单，all 则不筛除撤销行且修改所有账单。
- check 决定何时在账单表检查净额下限。before 在写入前，after 在全部写完、提交前，none 不检查。

```json
{"answer":{"before":[],"total":"","empty":"","visible":"","check":""},"ready":false}
```
