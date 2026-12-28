"""D5 held-out tasks. No browser, solution or scoring code is loaded to prepare a paper."""
from dataclasses import dataclass


@dataclass(frozen=True)
class _Task:
    title: str
    guide: str
    brief: str
    markers: str
    initial: tuple[str, ...]


_CHOICES = ("choice-1", "choice-2", "choice-3")
_CHOICE_MARKERS = "三个选项按钮 choice-1 至 choice-3，各含名称，aria-pressed 表示当前项。详情正文 panel。"
_TABLE = ("row-1", "row-2", "row-3", "total", "mode", "filter")
_TABLE_MARKERS = ("数据行 row-1 至 row-3（按原始编号，行内含名称与数值，按显示顺序排列 DOM），"
                  "汇总 total，操作按钮 mode，筛选开关 filter。")
_FORM = ("first", "saved", "save", "reset")
_FORM_MARKERS = ("输入框 first，已保存结果 saved，保存按钮 save，还原按钮 reset，"
                 "错误文字 error。未报错时隐藏 error。")

_TASKS = {
    "library": _Task("借阅架", "fluent-2",
        "读者有三本书。山谷来信、远洋航海图与港口沿革、木版年画分别在 5月8日、5月12日、5月17日到期。"
        "初始选中第一本，详情只显示当前书名和到期日。选择另一本立即更新。\n"
        "只允许为第二本续借一次，续借后改到 5月26日。切换书目再返回，显示新的日期。"
        "续借按钮始终可见，不适用时禁用。",
        _CHOICE_MARKERS + "续借按钮 renew。", (*_CHOICES, "panel", "renew")),
    "routes": _Task("渡船换向", "material-3",
        "三条线路为海岛线、夜航线、观鸟线。初始都为去程，依次是东港至灯塔、南湾至古桥、西堤至沙洲。"
        "默认选中海岛线，详情按顺序列当前起点、终点。\n"
        "换向交换当前线路的起终点。各线路分别记忆方向，再次换向可还原。",
        _CHOICE_MARKERS + "换向按钮 reverse。", (*_CHOICES, "panel", "reverse")),
    "faq": _Task("参观问答", "accessibility",
        "问题依次是开放时间、团体预约如何调整参观人数、寄存地点。对应答案是周二至周日、提前两天、北门服务台。"
        "初始全部收起，只露出问题。\n"
        "最多展开一个答案，切换问题自动收起旧答案。再按当前问题收起，键盘也能完成开合。"
        "三个按钮共用一个答案区。",
        _CHOICE_MARKERS + "收起时隐藏 panel。", _CHOICES),
    "expenses": _Task("分类小计", "carbon",
        "三人同行，按以下顺序列费用。公交 9 元（交通）、茶点 15 元（餐饮）、渡船 42 元（交通）。"
        "初始显示全部原金额，汇总仅显示当前行金额之和。\n"
        "「人均」按三人均分，每行和汇总一起换算。再按恢复原金额。"
        "「仅交通」独立筛选，初始关闭。行与汇总都标元，不显示无关数字。",
        _TABLE_MARKERS + "mode 切换人均。", _TABLE),
    "trains": _Task("时刻排序", "typography",
        "按原顺序展示车次与发车时间，湖畔号 12:40 直达，跨江号 08:25 换乘，山城号 09:05 直达。"
        "汇总只显示当前车次数和单位趟。\n"
        "「时间排序」切换到按发车时间从早到晚，再按恢复原顺序。"
        "「仅直达」独立筛选，初始关闭。保留文字状态和前导零。",
        _TABLE_MARKERS + "mode 切换排序。", _TABLE),
    "energy": _Task("用电区间", "color",
        "按展厅、库房、走廊的顺序列用电量。今日分别为 12、10、8 度，昨日分别为 9、14、11 度。"
        "默认今日，按钮在两天间往返。\n"
        "「超过10度」只显示严格大于 10 度的区域，初始关闭。切换日期时重新应用当前筛选。"
        "每行只列当前用量，汇总只显示可见行总用量，均带度。超过阈值还要显示「超标」文字，未超过不显示该词。",
        _TABLE_MARKERS + "mode 切换日期。", _TABLE),
    "signup": _Task("活动报名", "accessibility",
        "报名表单初始已报 2 人，输入框预填 2。只接受 1 至 8 的整数，含两端。"
        "可输入越界值，保存时才校验。已保存结果只显示人数和单位人。"
        "输入错误时，提示中包含「人数」。",
        _FORM_MARKERS, _FORM),
    "booking": _Task("预订日期", "responsive-layout",
        "预订表单用两个文本输入框填写入住、退房日期，按 YYYY-MM-DD。初始为 2027-06-12、2027-06-15。"
        "退房必须晚于入住，否则保存时提示包含「退房」的错误。结果只显示已保存的两个日期，按入住、退房排序。"
        "窄屏输入框上下排列，宽屏从左到右并排。",
        _FORM_MARKERS + "退房输入框 second。", (*_FORM, "second")),
    "quota": _Task("定额分配", "design-tokens",
        "配额表单将 100 个名额分给甲、乙，初始分别为 60、40。两个输入框可分别修改，均为 0 至 100 的整数，"
        "允许暂时不满或超过总额。只有总和恰好为 100 才能保存，否则提示包含「总和」的错误。"
        "已保存结果只按甲、乙的顺序列两项数值。复用 --warning: #903900 显示错误。",
        _FORM_MARKERS + "乙的输入框 second。", (*_FORM, "second")),
    "cart": _Task("数量步进", "material-3",
        "为「山间步道纪念徽章」制作购买面板。单价 13 元，初始 1 件，限购 3 件。"
        "加减按钮每次改变一件。到上限禁用加号，到下限禁用减号。\n"
        "数量和总价分别显示当前数值和单位（件、元）。窄屏中操作区在商品信息下方，宽屏在其右侧。",
        "商品信息 product（含品名和单价），整个操作区 controls，减号 minus，加号 plus，数量 count，总价 total。",
        ("product", "controls", "minus", "plus", "count", "total")),
    "schedule": _Task("日程切换", "apple-hig",
        "周六有手作课（已订）和电影（可订），周日只有讲座（可订）。默认显示周六全部活动。"
        "「仅已订」对两天通用，初始关闭。无结果时列表改为「暂无预约」。\n"
        "窄屏日期选择在列表上方，宽屏在左侧。日程区只呈现所选日期符合条件的活动及文字状态。",
        "整个日期选择区 days，周六和周日按钮 sat、sun（aria-pressed 表示当前日期），开关 filter，日程区 agenda。",
        ("days", "sat", "sun", "filter", "agenda")),
    "mapkeys": _Task("地图图例", "responsive-layout",
        "在步道简图上用带文字的标记显示水源和驿站。水源有北泉、南泉，驿站只有松亭。"
        "两个图层开关初始都打开，可独立隐藏或显示对应标记。隐藏全部时，图中提示「未选图层」。\n"
        "窄屏图例在简图上方，宽屏在右侧。简图下方显示当前可见标记数量，单位处。",
        "整个图例 legend，水源开关 water，驿站开关 rest，简图 diagram（含可见地名或提示），数量 count。",
        ("legend", "water", "rest", "diagram", "count")),
    "reader": _Task("阅读字号", "typography",
        "文章标题「灯塔值班记」，正文「潮水退去以后，石阶尽头露出一枚小小的铜扣。」"
        "正文直接作为段落文本，初始 16px，标题更大。\n"
        "按钮「放大」只把正文增至 20px 并禁用自身。「还原」恢复 16px，正常字号时禁用还原。"
        "标题字号不随按钮操作改变。",
        "标题 title，正文段落 body，放大按钮 enlarge，还原按钮 reset。", ("title", "body", "enlarge", "reset")),
    "edition": _Task("双语版面", "fluent-2",
        "双语展板标题「灯下」，中文「门前的灯亮了。」和英文「The porch light is on.」。"
        "默认只显示中文。语言按钮在中英文之间切换，另有「双语」开关，默认关闭。\n"
        "双语时当前语言优先，切换语言会交换两段顺序。关闭双语保留当前语言。"
        "双语窄屏上下排列，宽屏左右并排。",
        "标题 title，语言按钮 swap，双语开关 dual，中文段落 zh，英文段落 en。",
        ("title", "swap", "dual", "zh")),
    "exhibit": _Task("展签浏览", "apple-hig",
        "三张展签依次为「风帆」配「棉线与木片」、「旧城墙上的雨水刻度」配「青砖与石灰」、"
        "「回声」配「黄铜」。一次仅展示一张，从首张开始，显示当前位置与总数（如 1/3）。\n"
        "上一张、下一张按钮到边界时禁用，不循环。每次翻页都更新标题、材料和位置。"
        "展签标题在材料上方且字号更大。",
        "当前标题 title，材料 material，位置 count，上一张按钮 prev，下一张按钮 next。",
        ("title", "material", "count", "prev", "next")),
}

TITLES = {name: spec.title for name, spec in _TASKS.items()}
GUIDES = {name: spec.guide for name, spec in _TASKS.items()}
VIEWPORTS = {name: ((360, 720), (1200, 800)) for name in _TASKS}
MARKERS = {name: spec.markers for name, spec in _TASKS.items()}
INITIAL = {name: spec.initial for name, spec in _TASKS.items()}


def task(case: str) -> str:
    spec = _TASKS[case]
    form = ""
    if "saved" in spec.initial:
        form = ("\n编辑时不提前更新结果。保存失败保留输入和上次结果，成功则更新结果并清除错误。"
                "还原按钮将输入恢复到最近成功保存的值并清除错误。")
    return (f"# {spec.title} · 离线 Web 原型\n\n{spec.brief}{form}\n\n"
            "360×720 和 1200×800 均须完整展示当前内容，无横向溢出，允许纵向滚动。"
            "宽窄切换保留操作状态，反馈即时更新。所有可操作控件均须鼠标和键盘可达。")
