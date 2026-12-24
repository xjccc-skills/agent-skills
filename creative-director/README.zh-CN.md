# Creative Director 2.0 使用指南

[English](README.md) · [第三方来源与许可](THIRD_PARTY_NOTICES.md)

插件只提供 [cinetic-native](skills/cinetic-native/SKILL.md) 一个入口。选中后说明这次要做创意、分镜、制作、审片还是修改。默认使用 Studio v3，只有明确指定时才使用 Remotion v2。

| 客户端 | 调用方式 |
| --- | --- |
| Codex | 选择 `creative-director:cinetic-native` |
| Claude Code | 输入 `/creative-director:cinetic-native` |

## 安装和确认版本

请安装完整的 `creative-director` 插件。只复制 `skills/cinetic-native` 会缺少同包的 `vendor/cinetic-studio` 和许可证。

在 **agent-skills 仓库根目录**执行对应客户端的命令。若已添加同名市场，先确认来源，跳过重复添加。

**Codex 终端**

```sh
codex plugin marketplace add .
codex plugin add creative-director@xjccc-skills
```

**Claude Code 会话**

```text
/plugin marketplace add ./
/plugin install creative-director@xjccc-skills
```

使用已发布版本时，先确认远端市场包含所需版本，再把第一条命令的本地路径换成 `xjccc-skills/agent-skills`。安装后新开会话，核对来源、版本和入口。

## 从旧版迁移

插件名仍为 `creative-director`。从 1.0.0 升级到 2.0.0 时，请将提示词和自动化中的 `creative-director`、`storyboard`、`visual-review` 三个独立 Skill 换成上表中的唯一入口，明确写出要执行的阶段。旧命令没有别名。

如果试用过本次改动的早期草稿，即使版本号相同，也请核对安装来源和入口。只在草稿中出现过的 cinema v2 JSON 工具已移除，依赖它们的脚本需要另行迁移。

升级后如果仍看到旧入口，请检查客户端是否还加载着单独安装的副本。上游原版保留在 `vendor/`，由本插件内部读取。

## 直接使用

选中入口后直接描述任务。以下提示彼此独立，按需替换素材路径和限制。

**自由创作**

> 用 Cinetic Studio 把我提供的本地相册做成原创短片。看完整册后自主选片和决定时长，交付 MP4、可编辑工程和入片核对表。

**全册覆盖**

> 用 Cinetic，排除人物照和聊天截图，其余每张都要入片。允许部分照片只在总览中出现，请分开统计正文和仅总览的照片。

**严格选片和参考片**

> 从相册中只选 12 张不同照片，片尾和背景也限这 12 张。参考片只借鉴动静节奏，不复用画面、文案和音乐。

**只构思**

> 先给创作方向，指出最可能让观众看不懂的段落，说明如何试剪。不要开始制作。

**只排分镜**

> 设计一段 20 秒的无声短片。列出每个镜头的起止时间、原图编号、构图和转场，核对总时长和素材覆盖。不要渲染。

**只审片**

> 只审查附件中的成片，给出时间点、问题和建议。注明实际看过和听过的范围，保留原文件。

**修改与复验**

> 只调整中段节奏，保留已经认可的片头和结尾。另存新版，复查修改前后的衔接。

如果只提供描述，模型只能提出待验证的方案。指定参考片时，可以分别说明喜欢什么、要避免什么、哪些素材可以复用。未指定主题、长度和风格时，由创作者结合本次素材判断。试片要看前后镜头能否接得上，也要看整段是否值得保留。

## 运行与排查

默认使用 Studio v3。用实际制作环境的 Python，从仓库根目录运行所选命令。第二条只用于明确指定的 Remotion v2，路径要换成本地固定版本的 `skills/cinetic` 目录。

```sh
python3 -B creative-director/skills/cinetic-native/scripts/preflight.py studio
python3 -B creative-director/skills/cinetic-native/scripts/preflight.py remotion --source /absolute/authorized/checkout/skills/cinetic
```

- `sourceVerified` 为假时，按 `sourceErrors` 核对目录、文件和版本。保留上游文件原样，将工程及缓存写到其他目录。
- `preflightPassed` 为假时，检查 `dependencies` 和 `tools`。Studio 预检需要 NumPy、SciPy、OpenCV、skia-python、uharfbuzz，以及 6 或以上版本的 FFmpeg 和 ffprobe。
- 预检成功后，`nativeRenderVerified` 和 `productionReady` 仍为假，属于预期结果。制作前另做隔离渲染测试。成片导出后核对素材、节奏和声音，说明未能实际观看或听取的部分。
- 缺少依赖时，先报告阻塞项。下载、外传素材或付费前须有相应授权。切换工作流程由用户决定。详见[运行检查](skills/cinetic-native/references/runtime.md)。

## 来源声明

[Cinetic](https://github.com/Leonxlnx/cinetic) 由 **Leonxlnx** 创作。插件原样收录 Cinetic Studio v3，保留 **Copyright (c) 2026 Leonxlnx** 和 [MIT 许可全文](vendor/cinetic-studio/LICENSE.txt)。xjccc-skills 维护接入入口、环境检查和[创意审片指南](skills/cinetic-native/references/creative-review.md)。Remotion v2 仅收录文件清单。

交付工程如果包含 Studio 源码，请一并保留原许可文件。照片、音乐、字体等素材分别核对来源和使用范围。详见[第三方声明与固定版本](THIRD_PARTY_NOTICES.md)。
