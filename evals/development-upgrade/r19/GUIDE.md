# 让自己的模型试做

给每款模型开一个新对话，仅发送 [TRY.md](TRY.md) 的内容或该文件的固定版本直链。无需安装插件、Ollama 或 API Key。读不了链接的模型可以直接接收全文。不要给被测模型 PR 首页、评分器、仓库检索权限或别人的回答。若模型已经看过题目，单列为复测。

可以把下面的话和题目一起发给模型。

> 请只读取随附的单个题目文件，独立完成其中的两个任务。不要访问其他文件或搜索答案。严格按末尾的 JSON 格式返回八个函数体，不要解释。如果无法读取，请直接说明。

## 收卷和评分

把每个模型的原始 JSON 分别存为一个文件，例如 answers 下的 m01.json 和 m02.json。保留模型、版本、推理配置和运行时间记录，文件名可用匿名编号。评分由主持人在仓库根目录执行，使用 Linux 或 macOS、Python 3.12、Node 24。首次安装锁定的 TypeScript 依赖需要网络。对不受信任的答卷使用无凭据的隔离环境。脚本限制了源码语法，没有提供操作系统级沙箱。

~~~sh
npm ci --prefix evals/development-upgrade/r19 --ignore-scripts --no-audit --no-fund
python3 -B evals/development-upgrade/r19/check.py answers/*.json > scores.csv
~~~

每份有效 JSON 输出 A、B 两行。groups 的五位依次代表题中四个文件和完整调用链，建议按文本列打开。missed 是未通过组数，fixed 为 1 才是该题完整修复。语法或运行错误会在 rejected 中列出，对应模块退回未修复源码。顶层格式无效时该答卷标为 invalid，批处理会继续评分其余文件并以非零状态退出。不能只删除失败答卷再比较。

如需做空白、旧版和新版三组对比，以下命令生成三个不同指引的独立副本。每个副本发到不同的新会话，轮换顺序，不要让同一个会话看到多版。不要把单次交卷与 [多轮对照](protocol.md) 合并计分。

~~~sh
python3 -B evals/development-upgrade/r19/issue19.py blank > k7.md
python3 -B evals/development-upgrade/r19/issue19.py r18 > m3.md
python3 -B evals/development-upgrade/r19/issue19.py r19 > p9.md
~~~

## 使用本地 Ollama 多轮测试

想对比多个已安装的本地模型、观察返工过程时用这个入口。与上面的聊天版二选一。模型需要支持对话、结构化 JSON 输出及原生 Token 统计。先安装上文的项目依赖。运行器只访问本机 127.0.0.1 的 11434 端口，不自动拉取权重，不接收 API Key。请先退出已运行的 Ollama 应用或服务，在独立终端启动[仅本地模式](https://docs.ollama.com/faq)，等模型空闲后再测试。

~~~sh
OLLAMA_NO_CLOUD=1 ollama serve
~~~

在仓库根目录的另一个终端执行。先列出本地标签，再任选一种运行方式。示例名称替换成实际安装的完整名称。每次选择新的输出目录。

~~~sh
cd evals/development-upgrade/r19
python3 -B local19.py --list
python3 -B local19.py --models qwen2.5-coder:7b --tasks B --arms r19 --out ~/r19-smoke
python3 -B local19.py --models qwen2.5-coder:7b deepseek-coder:6.7b --repeats 2 --out ~/r19-pair
python3 -B local19.py --all --repeats 2 --out ~/r19-all
~~~

默认每个模型各做两题、三组、一次。两次重复时每模型共 12 次独立作答，最多 108 个请求。本地按模型串行，组间卸载。只测试明确有权限运行的模型。服务端版本、模型名称和权重摘要会保存在 records.jsonl。首次验证可用单题单组命令。正式比较应固定机器、版本和配置，并保持资源空闲。

结果目录里 summary.csv 是逐次评分，totals.csv 是汇总，errors.json 记录跳过和异常。统计只包括已完成记录。遇到模型不兼容时进程返回非零状态，请先检查是否每个模型与组都有相同的题目和次数，不能用缺组汇总做配对结论。回放不会请求 Ollama，仍需已安装的 TypeScript 依赖。可用下面的命令检查原始答卷是否能复现。

~~~sh
python3 -B local19.py --replay ~/r19-all/records.jsonl --out ~/r19-rechecked
diff -u ~/r19-all/summary.csv ~/r19-rechecked/summary.csv
~~~

## 让本地模型也直接读同一份题

进入上文的 r19 目录并按相同方式准备本地服务。要让已安装模型和其他聊天模型一样，一次只读 TRY.md 并提交一份 JSON，请运行以下命令。

~~~sh
python3 -B local19.py --all --sheet --out ~/r19-sheet
~~~

也可以用 `--models 名称1 名称2` 替代 `--all`。此模式只发一次原文，不加结构化输出约束，不自动重试，最多生成 3072 Token。每个模型的独立子目录保存 answer.json 和 receipt.json。sheet.csv 汇总两题完整数、漏检、五位得分、格式错误、原生 Token 与从请求到响应的耗时。耗时包含加载，不含评分。用量字段缺失时留空。截断或整体格式错误记零题完成，未评分的组数留空。多轮试验与单次交卷分开保存。

## 实测例子与常见问题

使用现有本地 Qwen2.5 Coder 1.5B Instruct GGUF，llama-cpp-python 0.3.38，CPU 四线程，上下文 8192，温度 0、种子 42、生成上限 3072。新会话只发一条 TRY.md 原文，未限制输出结构。实测输入 929、输出 195，共 1,124 Token。从加载模型至作答结束 22.127 秒，不含验收。详见[计量记录](sample/receipt.json)。

[原答](sample/answer.txt)在 JSON 外多加一层 Markdown 代码块，[严格模式](sample/strict.csv)标记为格式无效。可以保留原件，在 r19 目录单独运行下列命令诊断。只接受单个 JSON 代码块，不去除其他说明，不自动改写函数。输出 unwrapped 为 1 时单列，不能替换首次正式成绩。

~~~sh
python3 -B check.py --allow-fence sample/answer.txt
~~~

[诊断结果](sample/diagnostic.csv)显示 TypeScript 签名不匹配，Python 部分也提交了 JavaScript 声明。两道题均未修复。这是对单次交卷的独立验证，不属于多轮实验。
