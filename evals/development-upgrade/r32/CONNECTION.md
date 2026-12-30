# R32 的 ChatGPT HTTPS 连接

R32 保留原始 GPT 裸型号、low 档和 ChatGPT 登录。发题时通过 `codex exec -c` 临时定义 `r32_chatgpt`，指向官方 `https://chatgpt.com/backend-api/codex`。不写配置文件，不指定密钥、凭证命令、代理或备用模型。策略标识 `chatgpt_https` 记录请求的配置，不能单独证明实际链路或加速幅度。

## 为什么改用临时 ID

[R31 的 Mac 回执](history/README.md)中，预检和两份可评分正式卷均出现 2/5 至 5/5 的四条超时通知，再出现 HTTPS 回退警告。三份耗时中位数为 120.41 秒。通知数不能等同于实际握手次数，未保存的网络详情也无法还原。

核对 Codex 官方源码 `rust-v0.178.0` 后可解释 R31 的设置为何失效。

- [内置 OpenAI 默认启用 WebSocket](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/model-provider-info/src/lib.rs#L586-L631)。[保留 ID 校验](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/config/src/config_toml.rs#L970-L1039)允许 `openai` 保留默认字段。用户条目中 `supports_websockets` 的默认值恰好为 false，但[合并时](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/model-provider-info/src/lib.rs#L820-L882)只接受内置 OpenAI 的目录地址，不会更新其传输开关。相同 ID 下修改握手超时或重试上限也不可行。[两个旧的 WebSocket 功能开关](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/features/src/lib.rs#L2741-L2752)已移除。
- [原生重试逻辑](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/core/src/responses_retry.rs#L149-L230)区分无限重连和有限流重试，首次短等待可能不发通知。仅停用无限重连仍可能等到有限重试耗尽才回退。
- 新 ID 通过上述合并逻辑保留 `supports_websockets=false`。[活动连接判断](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/core/src/client.rs#L1510-L1522)据此关闭 WebSocket，[启动预热](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/core/src/session/startup_prewarm.rs#L311-L326)跳过握手，[Responses 请求](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/core/src/client.rs#L3025-L3065)直接进入 HTTP 分支。目标 URL 使用 HTTPS。

## 登录、型号和用量

[实现](native32.py)对登录、版本、目录、答题子进程统一去除 `OPENAI_*` 及 Codex API 密钥、访问令牌、刷新和撤销地址、登录客户端 ID 等环境覆盖。保留 CLI 的登录位置。每轮续测先从内置 OpenAI 目录核对原型号，允许同名的 `codex/` 目录写法，拒绝重复、能力冲突及不支持 low 的记录。每份签发前重查 ChatGPT 登录和 CLI 版本。目录可能使用本地缓存，不能单凭目录确认服务端授权。

- 别名指定 `name="OpenAI"`、`requires_openai_auth=true`、`forced_login_method="chatgpt"` 和 `wire_api="responses"`。沿用[本机登录管理器](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/model-provider/src/auth.rs#L323-L377)和[ChatGPT 默认地址](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/model-provider-info/src/lib.rs#L487-L506)。CLI 仍遵循[工作区路由](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/model-provider/src/provider.rs#L255-L301)与[受管提供方限制](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/core/src/config/mod.rs#L4344-L4362)，组织策略可能拒绝或替换所选 ID。
- 保留 OpenAI 名称和版本头。[目录缓存身份](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/model-provider/src/models_identity.rs#L26-L106)包含名称、地址、账号和请求头，未直接纳入临时 ID 或传输开关。[模型资料匹配](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/models-manager/src/manager.rs#L1340-L1374)仍依赖型号和可用目录。脚本不替换模型指令或试卷。缓存状态、受管策略和客户端版本仍可能影响实际上下文。
- 每题在新临时目录执行一次，保留 R31 的只读、临时、忽略用户配置和禁用工具选项。关闭无限重连，令 `request_max_retries` 和 `stream_max_retries` 均为 0，保留 180 秒上限。超时保留已收到的脱敏事件，失败不自动重发。CLI 内部仍可能[处理登录失效](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/core/src/client.rs#L2424-L2457)，一次启动不能保证底层只有一次网络请求。
- [官方 JSONL 输出](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/exec/src/event_processor_with_jsonl_output.rs#L691-L749)按轮次累加用量通知并写入终态。R32 仍用 [R31 投影](../r31/transport31.py)记录相同字段，不按提供方 ID 换算。报告用量不能代替账单，正式请求仍消耗 ChatGPT 额度。

## 验证范围

在仓库的 `evals/development-upgrade/r32` 目录运行以下命令。第一条完全模拟 CLI，第二条仅在空临时 HOME 和 CODEX_HOME 中调用本机 `--version` 与 `features list`。

```sh
python3 -B -m unittest -v test_native32
python3 -B -c 'from test_native32 import check_cli_configuration; check_cli_configuration()'
```

Linux 的 `codex-cli 0.172.0-alpha.2` 接受本轮配置，显示无限重连关闭，拒绝不存在的 ID 和字符串类型的 WebSocket 开关。此检查只验证配置解析。未登录账号、未调用真实模型，也未在 Mac 上测量新耗时。

实际续测时，分别统计 R32 回执的超时通知、HTTPS 回退警告、可评分比例和耗时中位数。若仍有回退警告，应将该回执标记为存在反例。零警告也不足以单独证明底层协议。若 CLI 不支持参数或组织策略限制提供方，保留已有回执并按宿主错误处理，不自动切换路径或重发。
