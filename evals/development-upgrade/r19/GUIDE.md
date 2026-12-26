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
