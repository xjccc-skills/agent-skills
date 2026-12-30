# R32 续测结果

型号 gpt-6.3-astra。R31 的预检不计正式分。原正式计分 2/2，原完整对照组 0 组，原记录保持不变。

正式计划 20 份，收到 20 份回执，已发未知 0 份，未发 0 份。计入离线判定后通过 18/20，其中 1 份按传输告警单列补判。

|范围|回执|计量份数|已知 Token|重连提示|已识别|超时提示|HTTPS 回退份数|耗时中位秒|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|原预检|1|1|12545|4|4|4|1|122.283|
|原正式|3|3|40831|12|10|10|3|119.458|
|本次续测|17|17|231816|0|0|0|0|10.772|
|正式合计|20|20|272647|12|10|10|3|11.454|
|含预检|21|21|285192|16|14|14|4|11.532|

传输错误不计内容分。终态用量有效就计入，包括拒收卷。缺失用量留空。带告警的完整末答经原评分器复核后进入内容对照，严格对照另列，均须同题整组齐全。

costs.csv 中 base_input 是同来源、同 CLI 和同一公共题面的 A 组输入，含基础上下文。guide_input_delta 是输入相对 A 的实测差值，可能含本机上下文波动。不能单独量出系统指令。缓存属于输入，推理属于输出，不能再加一次。字节与 Token 分列。

A 为仅题面，C 为完整材料，D、R、T 分别移除交付、审查、协作。配对差值取右减左。不同 CLI 的配对标明版本差异，不能据此单独归因于指南。

|序号|来源|题目|方式|组|传输|判定|
|---:|---|---|---|---|---|---|
|1|R31|plus-money2|demand|C|ok|通过|
|2|R31|plus-money2|demand|A|ok|通过|
|3|R31|plus-money2|fixed|C|warning|通过|
|4|R32|new-review2|demand|A|ok|通过|
|5|R32|new-review2|fixed|C|ok|通过|
|6|R32|new-review2|demand|C|ok|未过|
|7|R32|plus-review3|fixed|C|ok|通过|
|8|R32|plus-review3|demand|C|ok|通过|
|9|R32|plus-review3|demand|A|ok|通过|
|10|R32|eng21|demand|A|ok|通过|
|11|R32|eng21|demand|C|ok|通过|
|12|R32|eng21|fixed|C|ok|通过|
|13|R32|new-review2|demand|T|ok|通过|
|14|R32|new-review2|fixed|C|ok|通过|
|15|R32|new-review2|fixed|D|ok|通过|
|16|R32|new-review2|fixed|R|ok|通过|
|17|R32|new-review2|fixed|T|ok|通过|
|18|R32|new-review2|demand|C|ok|通过|
|19|R32|new-review2|demand|D|ok|通过|
|20|R32|new-review2|demand|R|ok|未过|
