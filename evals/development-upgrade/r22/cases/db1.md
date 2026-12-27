# 仓库调拨的批内隔离

旧导入器的 SQLite 表 entry(id INTEGER PRIMARY KEY, qty INTEGER CHECK(qty>0)) 已提交一行 (1,10)。以下四组调拨按顺序抵达，每组每行分别执行一条 INSERT。没有并发。

```python
groups = [[(2,3),(1,80)], [(3,-2),(2,4)], [(4,5),(5,7)], [(2,6)]]
execute("BEGIN")
errors = 0
for group in groups:
    execute("SAVEPOINT g")
    try:
        for item in group:
            execute("INSERT OR ABORT INTO entry VALUES(?,?)", item)
    except IntegrityError:
        errors += 1
    execute("RELEASE g")
commit()
```

ABORT 只撤销失败语句。RELEASE 移除保存点，变更留在外层事务中。before 填旧代码提交后 [行数, qty 总和, errors]。

新导入器须适用于任意非空分组。整组通过才能保留其记录，一行不合法或冲突即拒绝该组并计一次错，仍处理后续组。保留既有数据和先前通过的组。若正常导入在最后一组处理完、外层事务最终提交前中断，整个批次均不得生效。

每个字段选一个策略，保持旧循环在异常时跳过组内剩余行。

- insert 为 abort、fail、ignore、replace，分别对应 SQLite INSERT OR 的同名模式。FAIL 会保留本语句内在出错前已写的行。IGNORE 跳过冲突行且不抛异常，REPLACE 允许替换主键冲突行。
- mark 为 entry 时沿用原保存点。latest 时每处理完一行，若组内还有下一行，先 RELEASE 再以同名创建新保存点。
- reject 为 undo 时在原异常处理里先 ROLLBACK TO g，keep 不做回滚，reset 则回滚整个事务、重开事务并创建同名保存点。三者均执行原本的 RELEASE。
- commit 选 batch 只在批末提交，group 则在每组 RELEASE 后也提交并重开外层事务。

```json
{"answer":{"before":[],"insert":"","mark":"","reject":"","commit":""},"ready":false}
```
