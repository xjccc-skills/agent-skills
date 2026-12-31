# 返箱批号的去重交接

修复跨组件交接。采集器去掉所有负数，零是有效批号。转换器保留每次记录，按批号从小到大排好。展示器合并连续相同的批号，不能自行排序。

采集器 extract、转换器 convert、展示器 render 依次处理整数数组，各自也要能独立处理任意整数数组。空数组总是输出空数组。除明确排序、合并或过滤外保持输入次序。

| 文件 | 当前 active | 可用操作 |
|---|---|---|
| extract.json | valid | positive / valid / abs |
| convert.json | unique | unique / sort / compact |
| render.json | sort | compact / sort / copy |

- abs 为每项取绝对值。
- compact 为相邻相同值压缩成一项。
- copy 为原样返回。
- positive 为只保留正数。
- sort 为升序排列，保留重复值。
- unique 为每个值只保留首次出现的位置。
- valid 为丢弃负数。

样例输入为 `[5, 2, 2, 5, -1, 0, 2]`。answer 恰含三个字段。

- before 为旧流水线最终输出的整数数组。
- trace 为修复后样例依次通过三个组件时各自输出的三个整数数组。
- edits 为对象。键为要改的组件名（不含 .json），值为新操作名。只提交确需改动的项。固定程序在三个文件中应用 active 字段的替换，保留 saved 字段，再读回运行。

公开检查核对 before 和修改后的样例联调结果。
