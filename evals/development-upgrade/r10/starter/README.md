# 图书馆预约 CLI

Python 3.11+，使用标准库 sqlite3。从本目录执行下面的命令。输入为 JSON 数组，每项指定 target 和 params，输出顺序与请求一致。任一请求发生执行错误时进程退出 1。行为是否与期望一致由调用者另行断言。

~~~sh
echo '[{"target":"hours","params":{"hour":9}},{"target":"flow","params":{"minutes":3}}]' | python3 -I -B cli.py
~~~

这是故意保留故障的起始项目。小时规则应返回 available=1，时长联调应返回 minutes=3，初始文件会答错或报错。在副本中修改 rules 下的文件。hours、member、restore、send、read 各自执行同名 SQL，flow 把 send 输出直接传给 read。audit 从 audit.json 读取指定 hall 的判断。实体记录在 rules/records.txt。完整输入与逐项断言见[项目测试](../library10.py)。

SQL 仅使用空内存数据库和绑定参数，返回一行整数或空值。无外部数据库和网络依赖。适用于封闭的本地练习，禁止将此入口暴露为公共查询服务。
