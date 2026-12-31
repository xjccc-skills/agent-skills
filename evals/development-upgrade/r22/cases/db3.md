# 保留身份的区域换号

SQLite 的 seat(id INTEGER PRIMARY KEY, zone, code, UNIQUE(zone,code)) 按区域限制座位编号唯一。正常编号均为 1 到 999 的整数。迁移期间事务内可出现其他临时编号。旧版在同一区域按 id 升序依次执行以下单行更新，全部提交。

```python
# 初始五行 id 分别为 1,2,3,4,5，区域为 1，code 等于 id。
changes = {1:3, 2:5, 3:1, 4:6, 5:4}
for key in sorted(changes):
    execute("UPDATE OR IGNORE seat SET code=? WHERE id=?", (changes[key], key))
```

唯一约束逐条生效，冲突时 IGNORE 无声跳过该行。before 为旧版提交后按 id 升序排列的 code 数组。

新版变更表可以只包含部分已存在的 id，目标均为正常编号。必须支持任意区域内的交换或循环及跨区域重号。结果以所有变更同时生效为准。最终编号冲突须报错并完整保留旧表。成功保留所有行和身份，未选座位不变。两阶段间中断也必须保留原状。只能按下列选项组合，不另加校验。

- stage 对选中行作临时更新。none 跳过，negate 置为原 code 的负数，raised 置为原 code 加 1000，shared 全置为 0。临时更新发生唯一冲突就抛错。
- order 为 pass 时按 id 升序对整个变更表执行临时更新，再按同序写目标值。pair 时逐个 id 做完临时更新和目标写入再处理下一个。
- conflict 仅用于写目标值。ignore 跳过冲突行，abort 抛错，replace 删除与目标冲突的其他行再继续。
- unit 选 both，仅在全部操作成功后提交。split 还会在每轮临时阶段结束、开始写目标前提交并重开事务。任一模式遇抛错或中断均回滚当前事务。正常执行完毕一律报告成功。

```json
{"answer":{"before":[],"stage":"","order":"","conflict":"","unit":""},"ready":false}
```
