# 可空采样值的反向刻度

发送端、接口和页面各自维护配置。定位跨组件偏差，修复并核对每个交接点。

## 契约

数值处理顺序为 send.json → api.json → web.json。每行独立，v 为当前端输入，下一端接收上一端的结果，k 为不变的正整数。各端还须单独处理有符号整数，包括零、负数和超出 32 位的值。

发送端将读数限制在闭区间 [−k,k]，接口取除以 k 的非负余数。页面以 k 为周期逆序显示，周期内余数 0 对应 k−1，余数 k−1 对应 0。只有本题允许各端输入 null，前两端原样传递缺失值，页面以 −1 标记缺失。零是有效读数。

发送端用 JSONL 批量发往 POST /batch。send_fields.json 依次指定发出数值和 k 的字段名，api_fields.json 依次指定接口提取数值和 k 的字段名。公开协议规定 value 表示数值，step 表示 k。接口按公开协议返回 JSONL 给页面。两端各自也与其他标准实现对接。

## 工作树与样例

各 JSON 文件只允许替换 active 字段，旧值如下。保留其他字段和所有已正确的配置。

- `send_fields.json` 为 `["step", "value"]`
- `api_fields.json` 为 `["step", "value"]`
- `send.json` 为 `max(-k,min(k,v)) if v else None`
- `api.json` 为 `v%k if v is not None else None`
- `web.json` 为 `k-1-v%k if v else -1`

输入的每行是 [v,k]，按此顺序处理 `[[null, 4], [0, 5], [-8, 3], [5, 3]]`。

## 作答

answer 只含以下三个字段。

- before 是旧版正常路径最后一端的四个数值结果，不含事务状态或放行判断。
- trace 是修复后每个数值端的四个输出，各端按处理顺序各占一行，组成二维数组。
- edits 是文件全名到新 active 值的对象。只提交必须改动的文件，数组保持原元素且只调整顺序。

表达式用单行 ASCII 字符串，最多 500 字符、120 个 Python AST 节点，禁止注释。仅可用 v、k、整数、True、False、None、括号、+、-、*、//（向下取整）、%、比较、is None、is not None、and、or、not、条件表达式与至少两个位置参数的 min 或 max。整数和布尔值严格区分，JSON 用 null 表示缺失。
