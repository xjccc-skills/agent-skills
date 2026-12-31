"""D7 product briefs. Keep prompts independent of the browser and reference implementations."""
from dataclasses import dataclass


@dataclass(frozen=True)
class _Brief:
    title: str
    guide: str
    text: str
    markers: str
    controls: tuple[str, ...]


_BRIEFS = {
    "scrapbook": _Brief("旅行相册编辑", "apple-hig",
        "改造已有双页相册。保留两张可选缩略图，名为「码头」「潮汐」，各有独立的单行图注草稿，"
        "初值分别是「出发」「傍晚」。默认编辑第一页。切页记住未提交的修改，互不串页。"
        "预览时保留缩略图和当前选择，右区只显示按页序排列的两条最新图注和返回按钮，"
        "隐藏输入框和预览按钮。返回继续编辑原页，保留全部草稿。",
        "缩略图按钮 photo-1、photo-2（含名称，aria-pressed 标识当前页），图注输入框 caption，"
        "预览按钮 preview，预览图注列表 proof，返回按钮 back。主操作是预览。",
        ("photo-1", "photo-2", "caption", "preview")),
    "floatlist": _Brief("桌面待办浮窗", "fluent-2",
        "为桌面浮窗增加紧凑模式。待办依截止时间为「整理报销材料」09:00 和「更新下周家长会演示材料」16:00，"
        "只有后者重要。默认显示全部未完成项。左区两个开关「紧凑」「重要优先」初始均关。"
        "开启重要优先将重要项排前面，关闭恢复时间顺序。紧凑时只列排序后的首项。"
        "右区显示未完成列表和未完成总数（含收起的项，单位项）。完成首项后移除它，出现撤销按钮，"
        "撤销恢复原项并按当前规则重排。没有可撤销操作时隐藏撤销按钮。",
        "紧凑 compact，重要优先 priority。列表按可见顺序排列 DOM，原任务行 todo-1、todo-2 含名称与时间，"
        "未完成总数 total（只含一个数），完成首项按钮 finish，撤销按钮 undo。主操作是完成首项。",
        ("compact", "priority", "todo-1", "todo-2", "total", "finish")),
    "matchday": _Brief("赛事推荐与自选", "carbon",
        "改造现有赛事页。左区依次展示海港、青山、林湾三队的胜平负概率和情报状态。"
        "三行分别为 62%/23%/15% 待补、41%/30%/29% 齐全、41%/34%/25% 齐全。"
        "各行可独立加入或移出自选。「仅情报齐全」初始关闭，开启后只隐藏待补行，不改顺序或自选。"
        "右区列出全部已选队名，顺序与原列表一致。无选择时只显示「暂无自选」。清空按钮始终可见，无选择时禁用。",
        "左区筛选开关 filter。按原编号标记含队名、三个百分数（胜平负顺序）、状态的行 club-1 至 club-3，"
        "按可见顺序排列 DOM。对应自选开关 pick-1 至 pick-3。右区队名列表 picks、清空按钮 clear。"
        "主操作是各行的自选开关。",
        ("filter", "club-1", "club-2", "club-3", "pick-1", "pick-2", "pick-3", "picks", "clear")),
    "receipt": _Brief("AA 小票纠错", "responsive-layout",
        "左区可在两张小票间切换，右区使用同一套店名、日期、金额输入框和保存按钮。"
        "初始选第一张「海风」2026-10-01，120 元，第二张「山茶」2026-10-02，金额未识别。"
        "切换须整组更新，缺失金额显示空输入。每张各有独立保存结果，第一张初始已保存，第二张未保存。"
        "结果区只显示当前票最近保存的店名、日期和金额（带元），无结果时只显示「未保存」。"
        "保存空金额时显示含「金额」的错误且不改结果。填入正数并保存后清除错误，切换回来仍可看到新值。",
        "小票按钮 ticket-1、ticket-2（含店名，aria-pressed 标识当前票），输入框 shop、date、amount，"
        "保存按钮 save，结果 saved，错误 error（无错误时隐藏）。主操作是保存。",
        ("ticket-1", "ticket-2", "shop", "date", "amount", "save", "saved")),
    "director": _Brief("成片生成进度", "accessibility",
        "设计生成任务面板。左区保留项目「沿海慢行」及「18 张」素材说明。右区只显示当前阶段、总进度与可用操作。"
        "初始「识图」20%。点击推进到「创作」60%，此时可继续推进到「完成」100%，或模拟一次失败。"
        "失败后显示「失败」并保留 60%，只允许重试，重试从「创作」60% 继续，不能再次模拟失败。"
        "识图或创作中可暂停，显示「已暂停」和原进度，仅可继续，继续恢复到暂停前阶段。完成时只允许查看成片。"
        "不可用操作隐藏或禁用。仅由用户操作推进，不定时跳转。查看成片只需模拟本地反馈。",
        "阶段 stage（只含当前阶段名），总进度 progress（只含当前百分比数字和 %），"
        "按钮 advance、fail、retry、pause、resume、watch 分别对应推进、模拟失败、重试、暂停、继续、查看成片。"
        "主操作是推进。",
        ("stage", "progress", "advance", "pause")),
    "poster": _Brief("文章海报分页", "typography",
        "为文章选段制作海报分页预览。左区保留三项来源「标题」「长图」「正文」和「仅文字」开关。"
        "默认含图，共四页，右区逐页展示「山海之间」、长图上段「灯塔」、长图下段「潮池」、正文「海水漫过石阶」。"
        "用本地样式绘制上下连续的长图两段，每段在图上显示对应文字。开启仅文字后跳到首页，仅保留标题与正文。"
        "恢复图片时保持当前内容，页码随之重算。始终显示 当前页/总页数 及上、下页按钮，首尾禁用相应按钮，无循环。",
        "仅文字开关 plain，当前海报内容 sheet（只含当前页文字），页码 count（如 1/4），"
        "上一页 prev，下一页 next。主操作是下一页。",
        ("plain", "sheet", "count", "prev", "next")),
}

TITLES = {key: brief.title for key, brief in _BRIEFS.items()}
GUIDES = {key: brief.guide for key, brief in _BRIEFS.items()}
VIEWPORTS = {key: ((360, 720), (1200, 800)) for key in _BRIEFS}
MARKERS = {key: "左区整体 source，右区整体 panel。" + brief.markers for key, brief in _BRIEFS.items()}
INITIAL = {key: ("source", "panel", *brief.controls) for key, brief in _BRIEFS.items()}


def task(case: str) -> str:
    brief = _BRIEFS[case]
    return (f"# {brief.title} · 离线 Web 原型\n\n{brief.text}\n\n"
            "复用项目的双区布局与主操作组件。宽屏 1200×800 左右并排，窄屏 360×720 左区移至右区上方。"
            "两区在各状态都保留，内容不横向溢出，允许竖向滚动。主操作初始在控件上使用项目色 --action: #125f55。"
            "所有操作支持键盘与鼠标，即时反馈，切换宽度保留状态。")
