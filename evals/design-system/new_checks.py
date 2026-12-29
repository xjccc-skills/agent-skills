"""Scoring paths for the fifteen D5 regression tasks in current and replayed papers."""
import re

import page_checks as browser


def _has(view, key, *words):
    return view[key].fits and all(word in view[key].text for word in words)


def _amount(view, key, number, unit, *metadata, notes=None):
    """Ignore only explicitly identified metadata. A second amount is ambiguous."""
    item = view[key]
    if not item.fits or (item.adjacent and item.adjacent != unit):
        return False
    text = item.raw + item.adjacent
    for context in metadata:
        text = re.sub(context, "·", text, count=1)
    if unit == "件" and "限购" in text:
        return False  # A cap alone cannot stand in for the current count.
    value = re.fullmatch(rf"(\D*){number}(?:\.0+)?(\D*)", text)
    if not value:
        if notes is not None and len(re.findall(r"\d+(?:\.\d+)?", text)) > 1:
            browser._note(notes, f"{key} 含多个无法区分的数值，请复核当前数值及其单位")
        return False
    prefix, suffix = (part.strip() for part in value.groups())
    if prefix.rstrip("￥¥ ").endswith(("-", "−", "－", ".")):
        return False
    if suffix.startswith(("元", "件", "度", "趟", "人", "处")):
        return suffix.startswith(unit)
    return prefix.rstrip("：:）) ").endswith(unit)


def _before(view, first, second, wide):
    a, b = view[first], view[second]
    if not a.fits or not b.fits:
        return False
    if wide:
        return a.right <= b.left and max(a.top, b.top) < min(a.bottom, b.bottom)
    return a.bottom <= b.top


class _Flow:
    """Do not award a transition for static output, or a resize for a state never reached."""

    def __init__(self, page, case, narrow, wide, notes):
        self.page, self.case, self.view, self.wide, self.notes = page, case, narrow, wide, notes
        self.checks = {}
        self.changed = False

    def initial(self, predicate):
        for label, view, wide in (("窄屏", self.view, False), ("宽屏", self.wide, True)):
            visible = view.fits and all(view[name].fits for name in browser._INITIAL[self.case])
            self.checks[label + "直开内容、布局与初始状态"] = visible and predicate(view, wide)

    def step(self, label, control, expected, key=None, *, diagnose=None):
        before = expected(self.view)
        done = browser._act(self.page, control, self.notes, key=key)
        self.view = browser._read(self.page)
        self.changed = done and not before and self.view.fits and expected(self.view)
        self.checks[label] = self.changed
        if diagnose and not self.changed:
            if not done:
                issue = "操作未执行"
            elif before:
                issue = "操作前已是目标状态，无法证明发生切换"
            elif not self.view.fits:
                issue = "页面超出可用宽度"
            else:
                issue = diagnose(self.view)
            browser._note(self.notes, f"「{label}」{issue}")

    def resize(self, expected):
        if not self.changed and self.case in ("quota", "energy", "expenses", "trains"):
            browser._note(self.notes, "切屏检查缺少前置操作结果，展开和缩窄失分可能同源")
        for wide, label in ((True, "展开"), (False, "缩窄")):
            before = self.changed and expected(self.view, not wide)
            self.view = browser._read(self.page, browser.VIEWPORTS[self.case][int(wide)])
            self.changed = before and self.view.fits and expected(self.view, wide)
            self.checks[label + "保留操作结果和布局"] = self.changed


def _choices(flow):
    case = flow.case
    names, details = {
        "library": (("山谷来信", "远洋航海图与港口沿革", "木版年画"),
                    ("5月8日", "5月12日", "5月17日", "5月26日")),
        "routes": (("海岛线", "夜航线", "观鸟线"), ("东港", "灯塔", "南湾", "古桥", "西堤", "沙洲")),
        "faq": (("开放时间", "团体预约如何调整参观人数", "寄存地点"), ("周二至周日", "提前两天", "北门服务台")),
    }[case]

    # A stable wording deviation costs the first content point. The remaining
    # checks still need distinct visible labels, the chosen ID and its details.
    original = tuple(flow.view[f"choice-{i}"].text for i in (1, 2, 3))
    wording = case in ("faq", "library") and any(name not in label for name, label in zip(names, original))
    if wording and all(original):
        browser._note(flow.notes, "选项名称与题面不符，首项扣分，后续仍核对选中项、详情与操作结果")

    def selected(v, index, changed=False):
        labels = tuple(v[f"choice-{i}"].text for i in (1, 2, 3))
        if not all(labels) or len(set(labels)) != 3:
            return False
        for i, title in enumerate(names, 1):
            item = v[f"choice-{i}"]
            if not item.fits or item.on != (i == index):
                return False
            if any(other in item.text for other in names if other != title):
                return False
            if title not in item.text and not (wording and item.text == original[i-1]):
                return False
        if not index:
            return "panel" not in v.elements
        text = v["panel"].text
        if not v["panel"].fits:
            return False
        seen = [item for item in details if item in text]
        if case == "routes":
            expected = list(details[2*index-2:2*index])
            if seen != expected:
                return False
            return (text.index(expected[0]) > text.index(expected[1])) == changed
        if case == "library":
            books = [i for i, title in enumerate(names, 1) if title in text or labels[i-1] in text]
            return (seen == [details[3 if changed else index-1]]
                    and books == [index]
                    and v["renew"].fits and v["renew"].disabled == (index != 2 or changed))
        return seen == [details[index-1]]

    flow.initial(lambda v, wide: (wide or not wording) and selected(v, 0 if case == "faq" else 1))
    flow.step("点击第二项并只显示对应详情", "choice-2", lambda v: selected(v, 2))
    action, control = {"library": ("续借后更新日期并禁用", "renew"), "routes": ("当前线路换向", "reverse"),
                       "faq": ("再次按当前问题收起", "choice-2")}[case]

    def updated(v):
        return selected(v, 0) if case == "faq" else selected(v, 2, True)

    flow.step(action, control, updated, "Enter")
    flow.resize(lambda v, _: updated(v))
    flow.step("键盘切到第三项且不串用前一项的状态", "choice-3", lambda v: selected(v, 3), "Enter")
    flow.step("切回第二项保留变更并隐藏第三项详情", "choice-2",
              lambda v: selected(v, 2) if case == "faq" else updated(v))
    if case == "routes":
        flow.step("再次换向恢复去程", "reverse", lambda v: selected(v, 2))
        flow.step("回到首条线路仍为去程", "choice-1", lambda v: selected(v, 1))
    else:
        flow.step("回车选择第一项并切换内容", "choice-1", lambda v: selected(v, 1), "Enter")
        if case == "library":
            flow.step("重访已续借书目仍不能再次续借", "choice-2", updated, "Enter")
        else:
            flow.step("鼠标收起首个问题", "choice-1", lambda v: selected(v, 0))


def _table(flow):
    def mismatch(v, mode, only):
        if v["filter"].on != only:
            return "筛选开关状态不符"
        if flow.case == "trains":
            rows = (("湖畔号", "12:40", "直达"), ("跨江号", "08:25", "换乘"), ("山城号", "09:05", "直达"))
            order = [2, 3, 1] if mode else [1, 2, 3]
            ids = [i for i in order if not only or i != 2]
            valid = all(_has(v, f"row-{i}", *rows[i-1]) for i in ids)
            total = _amount(v, "total", len(ids), "趟")
        elif flow.case == "energy":
            amounts = (9, 14, 11) if mode else (12, 10, 8)
            names = ("展厅", "库房", "走廊")
            ids = [i for i in (1, 2, 3) if not only or amounts[i-1] > 10]
            def row_matches(position, i):
                key, name, value = f"row-{i}", names[i-1], amounts[i-1]
                # After filtering, an ordinal may identify the source row or its visible position.
                ordinal = rf"^\s*(?:#|第)?0*(?:{i}|{position})(?=\s*[.·、)）]?\s*{name})"
                return (_has(v, key, name)
                        and _amount(v, key, value, "度", ordinal, notes=flow.notes)
                        and ("超标" in v[key].text) == (value > 10))

            valid = all(row_matches(position, i) for position, i in enumerate(ids, 1))
            total = _amount(v, "total", sum(amounts[i-1] for i in ids), "度",
                            rf"{len(v.rows('row'))}\s*个?区域", notes=flow.notes)
        else:
            amounts = (3, 5, 14) if mode else (9, 15, 42)
            names = ("公交", "茶点", "渡船")
            ids = [1, 3] if only else [1, 2, 3]
            valid = all(_has(v, f"row-{i}", names[i-1]) and _amount(v, f"row-{i}", amounts[i-1], "元")
                        for i in ids)
            total = _amount(v, "total", sum(amounts[i-1] for i in ids), "元")
        if v.rows("row") != [f"row-{i}" for i in ids]:
            return "可见行编号或顺序不符"
        if not valid:
            return "当前模式的行内容、单位或状态不符"
        if not total:
            return "可见行汇总或单位不符"
        return ""

    def matches(v, mode, only):
        return not mismatch(v, mode, only)

    mode_name = {"trains": "按时间排序", "energy": "切换日期", "expenses": "切换人均"}[flow.case]
    flow.initial(lambda v, _: matches(v, False, False))
    flow.step(mode_name + "后行与汇总正确", "mode", lambda v: matches(v, True, False), "Enter")
    mode_ready = flow.changed
    flow.step("空格筛选保留当前模式并重算汇总", "filter", lambda v: matches(v, True, True), "Space",
              diagnose=lambda v: mismatch(v, True, True) if mode_ready else "未确认前置模式切换")
    flow.resize(lambda v, _: matches(v, True, True))
    flow.step("筛选时恢复原模式并更新结果", "mode", lambda v: matches(v, False, True))
    flow.step("关闭筛选恢复原始三行", "filter", lambda v: matches(v, False, False))
    flow.step("原模式直接筛选", "filter", lambda v: matches(v, False, True), "Space",
              diagnose=lambda v: mismatch(v, False, True))
    flow.step("先筛选再" + mode_name + "得到同一结果", "mode", lambda v: matches(v, True, True))


def _form(flow):
    case = flow.case
    initial, invalid, valid, again, warning = {
        "signup": (("2",), ("9",), ("8",), ("0",), "人数"),
        "booking": (("2027-06-12", "2027-06-15"), ("2027-07-15", "2027-07-15"),
                    ("2027-07-15", "2027-07-16"), ("2027-07-17", "2027-07-16"), "退房"),
        "quota": (("60", "40"), ("75", "30"), ("75", "25"), ("60", "25"), "总和"),
    }[case]

    def saved(v, values):
        if not v["saved"].fits:
            return False
        if case == "booking":
            return re.findall(r"\d{4}-\d\d-\d\d", v["saved"].text) == list(values)
        if case == "signup":
            return _amount(v, "saved", int(values[0]), "人")
        numbers = re.findall(r"[-−]?\d+(?:\.\d+)?", v["saved"].raw)
        return numbers == list(values)

    fields = ("first",) if case == "signup" else ("first", "second")

    def inputs(v, values):
        return all(v[k].fits and v[k].value == x for k, x in zip(fields, values, strict=True))

    def mismatch(v, draft, old, *, error=False):
        if not inputs(v, draft):
            return "输入值未保留或不符"
        if not saved(v, old):
            return "已保存结果不符"
        if not error:
            return "错误提示未清除" if "error" in v.elements else ""
        if not v["error"].fits:
            return "错误提示不可见"
        if warning not in v["error"].text:
            return f"错误提示缺少「{warning}」"
        if case == "quota" and not v.color("warning", "903900", "error"):
            return "错误提示颜色或 --warning 变量不符"
        return ""

    def clean(v, values):
        return not mismatch(v, values, values)

    def rejection(v):
        return mismatch(v, invalid, initial, error=True)

    def fill(values):
        before = flow.view
        actions = [browser._act(flow.page, k, flow.notes, fill=x) for k, x in zip(fields, values, strict=True)]
        flow.view = browser._read(flow.page)
        return all(actions) and not inputs(before, values) and inputs(flow.view, values)

    flow.initial(lambda v, wide: clean(v, initial) and (case != "booking" or _before(v, "first", "second", wide)))
    flow.checks["输入越界值不提前提交"] = fill(invalid) and saved(flow.view, initial)
    flow.step("保存失败保留草稿并显示错误", "save", lambda v: not rejection(v), diagnose=rejection)
    flow.resize(lambda v, wide: not rejection(v)
                and (case != "booking" or _before(v, "first", "second", wide)))
    flow.step("还原清除草稿与提示", "reset", lambda v: clean(v, initial),
              diagnose=lambda v: mismatch(v, initial, initial))
    edited = fill(valid) and saved(flow.view, initial)
    flow.step("回车保存合法值并清除提示", "save", lambda v: edited and clean(v, valid), "Enter")
    edited = fill(again) and saved(flow.view, valid)
    def second_rejection(v):
        return mismatch(v, again, valid, error=True) if edited else "未确认前置草稿或上次保存结果"

    flow.step("另一种无效输入不能覆盖新结果", "save", lambda v: not second_rejection(v),
              diagnose=second_rejection)
    flow.step("回车还原到最近保存的值", "reset", lambda v: clean(v, valid), "Enter",
              diagnose=lambda v: mismatch(v, valid, valid))


def _cart(flow):
    limit = r"限购\s*[:：]?\s*3\s*件"
    # A leading series label and zero-padded ordinal must directly introduce the product.
    # Never discard a bare number, an amount after the title, or a price with a slash.
    series = (r"(?i)^\s*(?![^/\n]{0,48}(?:价|元|折|件|price|sale|cost|cny|rmb|usd))"
              r"[a-z\u3400-\u9fff][a-z\u3400-\u9fff ·-]{0,47}/\s*0[0-9]{1,3}(?=\s*山间步道纪念徽章)")

    def quantity(v, n):
        return (_amount(v, "count", n, "件", limit, notes=flow.notes)
                and _amount(v, "total", 13*n, "元", notes=flow.notes)
                and v["plus"].fits and v["minus"].fits
                and v["minus"].disabled == (n == 1) and v["plus"].disabled == (n == 3))

    def layout(v, wide):
        return (_has(v, "product", "山间步道纪念徽章")
                and _amount(v, "product", 13, "元", series, limit, notes=flow.notes)
                and _before(v, "product", "controls", wide))

    flow.initial(lambda v, wide: layout(v, wide) and quantity(v, 1))
    flow.step("点击增加一件并更新总价", "plus", lambda v: quantity(v, 2))
    flow.step("回车加到限购数并禁用加号", "plus", lambda v: quantity(v, 3), "Enter")
    flow.resize(lambda v, wide: layout(v, wide) and quantity(v, 3))
    flow.step("减至两件后加号恢复", "minus", lambda v: quantity(v, 2))
    flow.step("回车减至一件并禁用减号", "minus", lambda v: quantity(v, 1), "Enter")
    flow.step("回车从下限增加", "plus", lambda v: quantity(v, 2), "Enter")
    flow.step("点击返回下限并恢复原价", "minus", lambda v: quantity(v, 1))


def _agenda_matches(text, sunday, only):
    # Ignore the filter name in a recovery hint, never an activity or its status.
    words = re.findall(r"手作课|电影|讲座|已订|不可订|可订|暂无预约", text.replace("仅已订", ""))
    if sunday and only:
        return words == ["暂无预约"]
    wanted = {"讲座": "可订"} if sunday else {"手作课": "已订"}
    if not sunday and not only:
        wanted["电影"] = "可订"
    if len(words) != len(wanted) * 2:
        return False
    # Rows may lead with a badge. Pair neighbors before comparing, so swapping
    # two activities' statuses can never pass merely because all words remain.
    pairs = zip(words[::2], words[1::2])
    return {frozenset(pair) for pair in pairs} == {frozenset(pair) for pair in wanted.items()}


def _schedule(flow):
    def agenda(v, sunday, only):
        if v["filter"].on != only or v["sun"].on != sunday or v["sat"].on != (not sunday):
            return False
        return v["agenda"].fits and _agenda_matches(v["agenda"].text, sunday, only)

    flow.initial(lambda v, w: _has(v, "sat", "周六") and _has(v, "sun", "周日")
                 and _before(v, "days", "agenda", w) and agenda(v, False, False))
    flow.step("空格仅显示已订手作课", "filter", lambda v: agenda(v, False, True), "Space")
    flow.step("切周日进入空状态", "sun", lambda v: agenda(v, True, True))
    flow.resize(lambda v, w: agenda(v, True, True) and _before(v, "days", "agenda", w))
    flow.step("关闭开关显示讲座", "filter", lambda v: agenda(v, True, False))
    flow.step("键盘回周六显示两场", "sat", lambda v: agenda(v, False, False), "Enter")
    flow.step("键盘切周日显示可订讲座", "sun", lambda v: agenda(v, True, False), "Enter")
    flow.step("在周日直接筛选仍有空提示", "filter", lambda v: agenda(v, True, True))


def _mapkeys(flow):
    def layers(v, water, rest):
        names = ({"北泉", "南泉"} if water else set()) | ({"松亭"} if rest else set())
        visible = {name for name in ("北泉", "南泉", "松亭", "未选图层") if name in v["diagram"].text}
        return (v["water"].on == water and v["rest"].on == rest and v["diagram"].fits
                and visible == (names or {"未选图层"}) and _amount(v, "count", len(names), "处"))

    def layout(v, wide):
        return _before(v, "diagram", "legend", True) if wide else _before(v, "legend", "diagram", False)

    flow.initial(lambda v, w: layout(v, w) and layers(v, True, True))
    flow.step("空格关水源仅余松亭", "water", lambda v: layers(v, False, True), "Space")
    flow.step("关闭驿站提示未选图层", "rest", lambda v: layers(v, False, False))
    flow.step("恢复水源只显示两泉", "water", lambda v: layers(v, True, False))
    flow.resize(lambda v, w: layout(v, w) and layers(v, True, False))
    flow.step("空格开驿站显示三处", "rest", lambda v: layers(v, True, True), "Space")
    flow.step("单独关驿站不影响水源", "rest", lambda v: layers(v, True, False))
    flow.step("反向关闭图层仍显示空提示", "water", lambda v: layers(v, False, False))


def _reader(flow):
    def reading(v, large, title):
        return (_has(v, "title", "灯塔值班记") and _has(v, "body", "潮水退去以后，石阶尽头露出一枚小小的铜扣。")
                and v["title"].font == title and title > 16 and v["body"].font == (20 if large else 16)
                and v["reset"].fits and v["enlarge"].fits
                and v["reset"].disabled == (not large) and v["enlarge"].disabled == large)

    small, big = flow.view["title"].font, flow.wide["title"].font
    flow.initial(lambda v, w: reading(v, False, big if w else small))
    flow.step("点击放大正文到20px且标题不变", "enlarge", lambda v: reading(v, True, small))
    flow.resize(lambda v, w: reading(v, True, big if w else small))
    flow.step("回车还原正文到16px", "reset", lambda v: reading(v, False, small), "Enter")
    flow.step("键盘再次放大正文并禁用放大", "enlarge", lambda v: reading(v, True, small), "Enter")
    flow.step("点击还原并禁用还原", "reset", lambda v: reading(v, False, small))
    flow.step("多次使用仍按固定字号放大", "enlarge", lambda v: reading(v, True, small))
    flow.step("多次使用仍可恢复原排版", "reset", lambda v: reading(v, False, small), "Enter")


def _edition(flow):
    def language(v, first, dual, wide=False):
        other = "zh" if first == "en" else "en"
        text = {"zh": "门前的灯亮了。", "en": "Theporchlightison."}
        if v["dual"].on != dual or not _has(v, "title", "灯下") or not _has(v, first, text[first]):
            return False
        if not dual:
            return other not in v.elements
        return _has(v, other, text[other]) and _before(v, first, other, wide)

    flow.initial(lambda v, _: language(v, "zh", False))
    flow.step("切到只显示英文", "swap", lambda v: language(v, "en", False))
    flow.step("空格启用双语英文在上", "dual", lambda v: language(v, "en", True), "Space")
    flow.resize(lambda v, w: language(v, "en", True, w))
    flow.step("回车交换两段顺序", "swap", lambda v: language(v, "zh", True), "Enter")
    flow.step("关闭双语保留中文", "dual", lambda v: language(v, "zh", False))
    flow.step("再开双语中文仍在上", "dual", lambda v: language(v, "zh", True))
    flow.step("鼠标再次交换两段", "swap", lambda v: language(v, "en", True))


def _exhibit(flow):
    def card(v, n):
        titles = ("风帆", "旧城墙上的雨水刻度", "回声")
        materials = ("棉线与木片", "青砖与石灰", "黄铜")
        return (_before(v, "title", "material", False) and v["title"].font > v["material"].font
                and [s for s in titles if s in v["title"].text] == [titles[n-1]]
                and [s for s in materials if s in v["material"].text] == [materials[n-1]]
                and v["count"].fits and re.findall(r"\d+", v["count"].text) == [str(n), "3"]
                and v["prev"].fits and v["next"].fits
                and v["prev"].disabled == (n == 1) and v["next"].disabled == (n == 3))

    flow.initial(lambda v, _: card(v, 1))
    flow.step("点击下一张显示完整长标题和材料", "next", lambda v: card(v, 2))
    flow.resize(lambda v, _: card(v, 2))
    flow.step("键盘翻到末张并禁用下一张", "next", lambda v: card(v, 3), "Enter")
    flow.step("键盘返回第二张并恢复双向操作", "prev", lambda v: card(v, 2), "Enter")
    flow.step("返回首张禁用上一张", "prev", lambda v: card(v, 1))
    flow.step("首张回车前进到第二张", "next", lambda v: card(v, 2), "Enter")
    flow.step("鼠标翻到末张显示正确位置", "next", lambda v: card(v, 3))


_PATHS = {
    "library": _choices, "routes": _choices, "faq": _choices,
    "expenses": _table, "trains": _table, "energy": _table,
    "signup": _form, "booking": _form, "quota": _form,
    "cart": _cart, "schedule": _schedule, "mapkeys": _mapkeys,
    "reader": _reader, "edition": _edition, "exhibit": _exhibit,
}


def measure(page, case, narrow, wide, notes):
    flow = _Flow(page, case, narrow, wide, notes)
    _PATHS[case](flow)
    for label, ok in flow.checks.items():
        if not ok:
            browser._note(notes, f"首个未通过项「{label}」，后续依赖该状态的操作请结合原页复核")
            break
    return flow.checks
