# 离线站点的本地日历

SQLite 的 clock 表存 UTC 整分钟 u、站点偏移 z、缓存日序号 d 和日内分钟 s。前两项为绝对值不超过十亿的整数，后两项为整数或 NULL。旧数据可能错误、缺失或已经正确。每行匹配一次 UPDATE 即触发一次审计写入，即使值不变。版本初始为 3。

```sql
INSERT INTO clock VALUES
 (-1,0,NULL,NULL),(-1480,-5,0,1),(1390,70,1,20),
 (1440,-1440,4,NULL),(0,0,NULL,0);

UPDATE clock SET d=(u+z)/1440,s=(u+z)%1440
 WHERE d!=(u+z)/1440 OR s!=(u+z)%1440;
```

SQLite 整数除法向零截断，余数符号跟随被除数。涉及 NULL 的 != 结果未知，WHERE 仅匹配真。before 填上述旧更新后 [s 为 NULL 的行数, d 的和, s 的和, 本次审计新增行数]，求和忽略 NULL。

新版每行记 x=u+z。要求 d 为 x/1440 向下取整，0≤s<1440，且 1440*d+s=x。只更新需要修复的行，重新执行不得重复审计。数据、审计与版本 4 必须原子生效。任一语句执行后可能崩溃，重开时未提交事务自动回滚，事务外语句自动提交。

- day 选 zero 算 x/1440，shift 算 (x-(x<0)*1439)/1440，bias 算 (x-1439)/1440。比较结果真为 1，假为 0。
- slot 选 raw 算 x%1440，abs 算 abs(x%1440)，wrap 算 (x%1440+1440)%1440，diff 算 x-1440*新日序号。
- touch 选 ne 沿用旧版两个 != 加 OR 的方式比较新值，is 改为两个 IS NOT 加 OR（将 NULL 与整数视为不同），empty 仅匹配 d 或 s 为空，all 更新全部。
- stamp 决定 PRAGMA user_version=4 的执行点。before 在 BEGIN 之前，inside 在 UPDATE 后 COMMIT 前，after 在 COMMIT 之后。

```json
{"answer":{"before":[],"day":"","slot":"","touch":"","stamp":""},"ready":false}
```
