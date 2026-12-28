# 航段起点换算

分别核对跨组件接口和 SQLite 迁移，修复里程数据偏差。

## 契约

数值处理顺序为 send.json → api.json → web.json → copy.json → read.json。每行独立，v 是当前端输入，下一端接收上一端的结果。k 是贯穿各端的正整数。各端还须独立处理负数、零与超 32 位整数。存入 SQLite 的输入及正确结果保证在有符号 64 位整数范围内。

发送端将相对位置加上基准 k。接口取不大于输入的最大偶数。展示端减回基准 k。复制到新表时乘 3，读取时除以 3 并向零取整。旧端口文档中的向下取整已废止。

发送端用 JSONL 向 POST /batch 提交数据，接口用 JSONL 返回页面。send_fields.json 和 api_fields.json 分别规定写入端、读取端处理数值和 k 的字段名，公开协议依次为 value、step。两端都需兼容标准实现，不能仅在互连时正确。

plan.json 必须在一个显式事务中依次完成建表、复制全部行、升级版本至 2，之后提交。关闭数据库重开后，从新表读数。提交前任一步骤中断（包括仅复制首行）并回滚，重开时版本须为 1 且无新表。源表及主键始终保持不变。

## 工作树与样例

仅修改各文件的 active 字段，以下是旧值。

- `send_fields.json` 为 `["step", "value"]`
- `api_fields.json` 为 `["step", "value"]`
- `send.json` 为 `v-k`
- `api.json` 为 `v//2*2`
- `web.json` 为 `v+k`
- `copy.json` 为 `3*v`
- `read.json` 为 `v//3`
- `plan.json` 为 `["schema", "begin", "copy", "version", "commit"]`

输入依次为以下 [v,k] 各行，沿用同一顺序。`[[5, 3], [-7, 2], [0, 1], [7, 4]]`

## 作答

answer 仅含以下三个字段。

- before 是旧版正常路径最后一个数值端的四个实际结果，按旧配置计算。忽略事务状态或是否放行。
- trace 是修复后每个数值端的四个输出，依处理顺序每端一行，组成二维数组。
- edits 是文件全名到新 active 值的对象，只列必须修改的文件。数组仅允许重新排列，其他配置项使用表达式字符串。公开检查核对 before 及修复后样例的末端数值。

每个表达式最多 500 个 ASCII 字符、120 个 Python AST 节点（包括表达式根、运算符、名称上下文）。只允许单行返回表达式，省略 return，不含注释或赋值。可使用当前参数 v、k、整数、True、False、None、括号、+、-、*、//（向下取整）、%、相等与大小比较、is None、is not None、and、or、not、条件表达式、至少两个位置参数的 min 或 max。布尔值与整数严格区分，JSON 中 None 写作 null。
