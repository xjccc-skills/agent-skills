# 实时日志的分块交接

采集器将消息列表打包成 UTF-8 字节流。单条消息不含换行，可为空。标准协议要求每条消息都用一个 LF 结尾。传输层可在任意字节间分块，包括一个字符内部。完整字节流总是合法 UTF-8，但流结束前最后一条记录可能缺少 LF。消费端应正确保留原字符，每收到含 LF 的块就立即提交所有完整记录，保留空行。到达 EOF 时丢弃未以 LF 结束的尾部。

旧版从消息 ["A","éx","Zz"] 出发。é 是一个字符，UTF-8 两个字节 c3 a9。旧采集器仅在消息之间加入 LF。旧消费端如下，块按 Python 字节切片。

```python
wire = "\n".join(["A","éx","Zz"]).encode("utf-8")
parts = [wire[:3],wire[3:5],wire[5:7],wire[7:]]
carry, lengths = "", []
for part in parts:
    lines = (carry + part.decode("utf-8", errors="replace")).split("\n")
    carry = lines.pop()
    lengths.extend(len(s) for s in lines)
```

逐块解码时孤立 c3 和孤立 a9 各生成一个替代字符，len 按字符计。before 填旧版 lengths。evidence 第一项为旧版 wire 字节数，接着填把独立构造的标准流（同样三条消息且末尾有 LF）送给旧消费端获得的全部 lengths。仍在第 3、5、7 字节后切块，第四块包括最后的 LF。

- pack 选 join 沿用旧采集器，all 在每条消息后添加 LF。
- decode 选 chunk 沿用旧解码方式，stream 使用增量解码器保留未完成字符，batch 等到 EOF 才合并所有字节一次解码。
- frame 对每次解码输出按 LF 切分，提交所有完整记录。carry 保留未完成片段拼到下次，split 将每个非空尾片段也立即提交并清空。
- finish 对 EOF 时仍保留的非空片段选 drop 丢弃或 flush 提交。

```json
{"answer":{"before":[],"evidence":[],"pack":"","decode":"","frame":"","finish":""},"ready":false}
```
