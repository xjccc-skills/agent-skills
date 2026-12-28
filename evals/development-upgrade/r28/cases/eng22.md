# 采样网格与预览结果

独立检查发布链路，修复跨组件处理并判断是否批准交付。

## 契约

数值处理顺序为 send.json → api.json → web.json → export.json → import.json。每行独立，v 是当前端输入，下一端接收上一端的结果。k 是贯穿各端的正整数。各端还须独立处理负数、零与超 32 位整数。

发送端按步长 k 向上对齐到 k 的整数倍，接口减 k，页面保留原值。导出端将值限制在 [0, 255]，导入端颠倒灰度，即返回 255 减输入，不再截断。

发送端用 JSONL 向 POST /batch 提交数据，接口用 JSONL 返回页面。send_fields.json 和 api_fields.json 分别规定写入端、读取端处理数值和 k 的字段名，公开协议依次为 value、step。两端都需兼容标准实现，不能仅在互连时正确。

columns.json 指定 CSV 列顺序，标准为 id、name、value、step。宿主以 UTF-8、全字段双引号及 LF 行尾写入文件，再按列名重读。名称含逗号、双引号、换行或空值时也须完整保留。

publish.json 独立返回布尔值。仅此处 v 为状态标志总和，1 同一批次、2 文件存在、4 字节及列序正确、8 导入正确、16 仅预览。k 为非负记录数。前四项齐全且非预览才批准。满足以上条件但只有表头时允许放行。

## 工作树与样例

仅修改各文件的 active 字段，以下是旧值。

- `send_fields.json` 为 `["value", "step"]`
- `api_fields.json` 为 `["value", "step"]`
- `send.json` 为 `v//k*k`
- `api.json` 为 `v-k`
- `web.json` 为 `v`
- `export.json` 为 `max(0,v)`
- `import.json` 为 `255-v`
- `columns.json` 为 `["step", "value", "name", "id"]`
- `publish.json` 为 `v==15 and k>0`

输入依次为以下 [v,k] 各行，沿用同一顺序。`[[-4, 3], [0, 2], [260, 2], [7, 4]]`

## 作答

answer 仅含以下三个字段。

- before 是旧版正常路径最后一个数值端的四个实际结果，按旧配置计算。忽略事务状态或是否放行。
- trace 是修复后每个数值端的四个输出，依处理顺序每端一行，组成二维数组。
- edits 是文件全名到新 active 值的对象，只列必须修改的文件。数组仅允许重新排列，其他配置项使用表达式字符串。公开检查核对 before 及修复后样例的末端数值。

每个表达式最多 500 个 ASCII 字符、120 个 Python AST 节点（包括表达式根、运算符、名称上下文）。只允许单行返回表达式，省略 return，不含注释或赋值。可使用当前参数 v、k、整数、True、False、None、括号、+、-、*、//（向下取整）、%、相等与大小比较、is None、is not None、and、or、not、条件表达式、至少两个位置参数的 min 或 max。布尔值与整数严格区分，JSON 中 None 写作 null。
