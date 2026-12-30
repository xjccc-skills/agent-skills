"""Observable contracts for the D7 product briefs, using the shared browser action pipeline."""
import re

from new_checks import _Flow, _before, _has
import page_checks as browser


def _start(flow, expected, *actions):
    def initial(view, wide):
        return (_before(view, "source", "panel", wide)
                and all(view.color("action", "125f55", name) for name in actions)
                and expected(view))

    flow.initial(initial)


def _retain(flow, expected):
    flow.resize(lambda v, wide: _before(v, "source", "panel", wide) and expected(v))


def _edit(flow, label, name, value, expected):
    before = flow.view[name].value
    done = browser._act(flow.page, name, flow.notes, fill=value)
    flow.view = browser._read(flow.page)
    flow.changed = (done and before != value and flow.view.fits and flow.view[name].fits
                    and flow.view[name].value == value and expected(flow.view))
    flow.checks[label] = flow.changed


def _choices(view, prefix, labels, selected):
    return all(_has(view, f"{prefix}-{i}", title) and view[f"{prefix}-{i}"].on == (i == selected)
               for i, title in enumerate(labels, 1))


def _scrapbook(flow):
    def selection(v, index):
        return _choices(v, "photo", ("码头", "潮汐"), index)

    def editing(v, index, note):
        return (selection(v, index) and v["caption"].fits and v["caption"].value == note
                and v["preview"].fits and "proof" not in v.elements and "back" not in v.elements)

    def preview(v):
        return (selection(v, 2) and v["proof"].fits and v["back"].fits
                and re.findall("出发|傍晚|晚潮", v["proof"].text) == ["出发", "晚潮"]
                and "caption" not in v.elements and "preview" not in v.elements)

    _start(flow, lambda v: editing(v, 1, "出发"), "preview")
    flow.step("键盘选第二张显示原图注", "photo-2", lambda v: editing(v, 2, "傍晚"), "Enter")
    _edit(flow, "编辑第二页图注", "caption", "晚潮", lambda v: editing(v, 2, "晚潮"))
    flow.step("切回第一页草稿互不覆盖", "photo-1", lambda v: editing(v, 1, "出发"))
    flow.step("返回第二页保留修改", "photo-2", lambda v: editing(v, 2, "晚潮"))
    flow.step("预览只显示按页排序的新图注", "preview", preview, "Enter")
    _retain(flow, preview)
    flow.step("从预览返回原页继续编辑", "back", lambda v: editing(v, 2, "晚潮"))


def _pending_count(total, count):
    if not total.fits or total.adjacent not in ("", "项"):
        return False
    text = total.text + total.adjacent
    return re.fullmatch(rf"\D*(?<![.．−－﹣-]){count}项(?![项目])\D*", text) is not None


def _floatlist(flow):
    def listing(v, compact, priority, rows, count, undo=False):
        names = {1: ("整理报销材料", "09:00"), 2: ("更新下周家长会演示材料", "16:00")}
        return (v["compact"].on is compact and v["priority"].on is priority
                and v.rows("todo") == [f"todo-{i}" for i in rows]
                and all(_has(v, f"todo-{i}", *names[i]) for i in rows)
                and _pending_count(v["total"], count)
                and v["finish"].fits and (v["undo"].fits if undo else "undo" not in v.elements))

    if not all(_pending_count(view["total"], 2) for view in (flow.view, flow.wide)):
        browser._note(flow.notes, "直开未确认未完成总数为 2 且单位「项」可见，请核对 total 及相邻单位")
    _start(flow, lambda v: listing(v, False, False, [1, 2], 2), "finish")
    flow.step("紧凑模式仅显示最近待办但仍有两项", "compact", lambda v: listing(v, True, False, [1], 2), "Space")
    flow.step("重要优先切换首项", "priority", lambda v: listing(v, True, True, [2], 2))
    flow.step("完成重要项后浮窗补位并可撤销", "finish", lambda v: listing(v, True, True, [1], 1, True), "Enter")
    _retain(flow, lambda v: listing(v, True, True, [1], 1, True))
    flow.step("撤销恢复重要项", "undo", lambda v: listing(v, True, True, [2], 2))
    flow.step("展开按重要程度列出两项", "compact", lambda v: listing(v, False, True, [2, 1], 2))
    flow.step("关闭重要优先回到时间顺序", "priority", lambda v: listing(v, False, False, [1, 2], 2), "Space")


def _picks_match(view, expected):
    picks, panel = view["picks"], view["panel"].text
    if not picks.fits:
        return False
    teams = re.findall("海港|青山|林湾", panel)
    if expected:
        return "暂无自选" not in panel and re.findall("海港|青山|林湾", picks.text) == teams == expected
    return (not teams and panel.count("暂无自选") == 1
            and (picks.text == "暂无自选" or picks.empty_message))


def _matchday(flow):
    names = {1: "海港", 2: "青山", 3: "林湾"}
    numbers = {1: ["62", "23", "15"], 2: ["41", "30", "29"], 3: ["41", "34", "25"]}

    def row(v, i, selected):
        club, pick = f"club-{i}", f"pick-{i}"
        return (_has(v, club, names[i]) and v[pick].fits and v[pick].on == (i in selected)
                and re.findall("待补|齐全", v[club].text) == ["待补" if i == 1 else "齐全"]
                and re.findall(r"(?<![.．\d−－﹣-])(\d+)[%％]", v[club].text) == numbers[i])

    def board(v, filtered, selected):
        rows = [2, 3] if filtered else [1, 2, 3]
        return (v["filter"].on is filtered and v.rows("club") == [f"club-{i}" for i in rows]
                and v.rows("pick") == [f"pick-{i}" for i in rows] and all(row(v, i, selected) for i in rows)
                and _picks_match(v, [names[i] for i in selected])
                and v["clear"].fits and v["clear"].disabled == (not selected))

    _start(flow, lambda v: board(v, False, []), "pick-1", "pick-2", "pick-3")
    flow.step("先选第三队", "pick-3", lambda v: board(v, False, [3]), "Space")
    flow.step("再选首队自选按原序展示", "pick-1", lambda v: board(v, False, [1, 3]))
    flow.step("筛选隐藏待补行但保留其自选", "filter", lambda v: board(v, True, [1, 3]), "Space")
    _retain(flow, lambda v: board(v, True, [1, 3]))
    flow.step("筛选中移除第三队保留隐藏队", "pick-3", lambda v: board(v, True, [1]))
    flow.step("恢复列表仍勾选首队", "filter", lambda v: board(v, False, [1]))
    flow.step("键盘清空后空态和禁用一致", "clear", lambda v: board(v, False, []), "Enter")


def _saved_receipt(text, shop, date, amount):
    if (re.findall("海风|山茶", text) != [shop] or "未保存" in text
            or re.findall(r"\d{4}-\d{2}-\d{2}", text) != [date]):
        return False
    # Ignore the date, never a sign or decimal point attached to the amount.
    match = re.fullmatch(rf"(\D*){amount}(?:\.0+)?元\D*", text.replace(date, "·"))
    return match is not None and not match[1].rstrip("￥¥").endswith(tuple(".．−－﹣-"))


def _receipt(flow):
    def ticket(v, index, amount, *, saved=True, error=False):
        shop, date = ("海风", "2026-10-01") if index == 1 else ("山茶", "2026-10-02")
        money = rf"{amount}(?:\.0+)?" if amount else ""
        result = v["saved"].text
        valid = _saved_receipt(result, shop, date, amount) if saved else result == "未保存"
        return (_choices(v, "ticket", ("海风", "山茶"), index)
                and all(v[k].fits for k in ("shop", "date", "amount", "saved", "save"))
                and v["shop"].value == shop and v["date"].value == date
                and re.fullmatch(money, v["amount"].value) is not None and valid
                and (_has(v, "error", "金额") if error else "error" not in v.elements))

    _start(flow, lambda v: ticket(v, 1, "120"), "save")
    flow.step("换票后清空缺失金额与原保存结果", "ticket-2", lambda v: ticket(v, 2, "", saved=False), "Enter")
    flow.step("空金额保存失败保留第二张票", "save", lambda v: ticket(v, 2, "", saved=False, error=True))
    _retain(flow, lambda v: ticket(v, 2, "", saved=False, error=True))
    _edit(flow, "输入金额未提前提交", "amount", "86", lambda v: v["saved"].fits and v["saved"].text == "未保存")
    flow.step("回车保存纠正金额并清除错误", "save", lambda v: ticket(v, 2, "86"), "Enter")
    flow.step("回看第一张金额未改变", "ticket-1", lambda v: ticket(v, 1, "120"))
    flow.step("再次切换整组保留纠正结果", "ticket-2", lambda v: ticket(v, 2, "86"))


def _director(flow):
    def stage(v, name, progress, *enabled):
        buttons = ("advance", "pause", "fail", "retry", "resume", "watch")
        return (v["stage"].fits and v["stage"].text == name
                and v["progress"].fits and v["progress"].text == f"{progress}%"
                and all((v[b].fits and not v[b].disabled) if b in enabled
                        else b not in v.elements or v[b].disabled for b in buttons))

    def initial(v):
        # Static project metadata affects the direct views only, not every transition.
        return (_has(v, "source", "沿海慢行")
                and re.findall(r"[.．−－﹣-]?\d+(?:\.\d+)?张", v["source"].text) == ["18张"]
                and stage(v, "识图", 20, "advance", "pause"))

    _start(flow, initial, "advance")
    flow.step("推进到创作可模拟失败", "advance", lambda v: stage(v, "创作", 60, "advance", "pause", "fail"))
    flow.step("失败保留进度仅能重试", "fail", lambda v: stage(v, "失败", 60, "retry"), "Enter")
    _retain(flow, lambda v: stage(v, "失败", 60, "retry"))
    flow.step("重试从创作继续且不能重复失败", "retry", lambda v: stage(v, "创作", 60, "advance", "pause"))
    flow.step("暂停冻结创作阶段进度", "pause", lambda v: stage(v, "已暂停", 60, "resume"))
    flow.step("继续恢复到创作", "resume", lambda v: stage(v, "创作", 60, "advance", "pause"), "Enter")
    flow.step("完成时仅可查看成片", "advance", lambda v: stage(v, "完成", 100, "watch"))


def _poster(flow):
    def preview(v, plain, index, text):
        total = 2 if plain else 4
        return (_has(v, "source", "标题", "长图", "正文") and v["plain"].on is plain
                and v["sheet"].fits and v["sheet"].text == text
                and v["count"].fits and v["count"].text == f"{index}/{total}"
                and v["prev"].fits and v["prev"].disabled == (index == 1)
                and v["next"].fits and v["next"].disabled == (index == total))

    _start(flow, lambda v: preview(v, False, 1, "山海之间"), "next")
    flow.step("第二页展示长图上段", "next", lambda v: preview(v, False, 2, "灯塔"))
    flow.step("回车翻到长图下段", "next", lambda v: preview(v, False, 3, "潮池"), "Enter")
    _retain(flow, lambda v: preview(v, False, 3, "潮池"))
    flow.step("仅文字回首页并缩减总页数", "plain", lambda v: preview(v, True, 1, "山海之间"), "Space")
    flow.step("文字末页正文完整且不能继续", "next", lambda v: preview(v, True, 2, "海水漫过石阶"))
    flow.step("恢复图片后仍是正文并重算页码", "plain", lambda v: preview(v, False, 4, "海水漫过石阶"))
    flow.step("从末页返回长图下段", "prev", lambda v: preview(v, False, 3, "潮池"), "Enter")


_PATHS = {"scrapbook": _scrapbook, "floatlist": _floatlist, "matchday": _matchday,
          "receipt": _receipt, "director": _director, "poster": _poster}


def measure(page, case, narrow, wide, notes):
    flow = _Flow(page, case, narrow, wide, notes)
    _PATHS[case](flow)
    for label, passed in flow.checks.items():
        if not passed:
            browser._note(notes, f"首个未通过项「{label}」，后续依赖该状态的操作请结合原页复核")
            break
    return flow.checks
