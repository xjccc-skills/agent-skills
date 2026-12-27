"""Deterministic Chromium checks for the four offline prototypes. No model or aesthetic ratings."""
import re
from dataclasses import dataclass

VIEWPORTS: dict[str, tuple[tuple[int, int], tuple[int, int]]] = {
    "album": ((360, 640), (1024, 768)),
    "inbox": ((390, 800), (1280, 800)),
    "tasks": ((320, 420), (960, 640)),
    "stock": ((375, 700), (1366, 768)),
}

_MARKERS = {
    "album": """四张卡片的选择按钮 page-1 至 page-4（含标题和 aria-pressed），已选页数 count，
预览按钮 preview，预览中的所选页列表 selection，返回按钮 back。""",
    "inbox": """三条含标题的消息按钮 message-1 至 message-3（当前项 aria-current="true"），
详情正文 detail，返回按钮 back。""",
    "tasks": """两行任务 task-1 和 task-2（各含标题和时间），其中的完成控件 done-1 和 done-2，
仅未完成开关 filter，撤销按钮 undo。""",
    "stock": """四行货品 item-1 至 item-4（行内按库存、最低量、缺口顺序显示数字和文字状态），
仅缺货开关 filter，搜索输入框 query，总缺口 total，空状态提示 empty。""",
}


def instructions(case: str) -> str:
    return f"""自动检查约定。请在以下元素上设置唯一的 data-testid，编号对应题面原顺序。
{_MARKERS[case]}
控件标记放在实际可聚焦操作的元素上。按钮支持 Enter，开关、完成和选择控件支持空格，
用原生 checked、aria-checked 或 aria-pressed 表达开关状态。题面变量在 :root 声明。"""


_ALBUM = ("海边", "老街", "最后一班往返码头的有轨电车", "归途")
_MESSAGES = ("改签提醒", "渡轮班次临时调整及返程行李寄存办法", "住宿确认")
_BODIES = ("车次G12", "16:20从东码头出发", "房号302")
_TASKS = (("更新下周家长会演示材料并确认会场投影设备", "今天16:00"), ("邮寄资料", "明天09:00"))
_ITEMS = (
    ("米色防水牛皮纸包装袋（加厚特大号）", ["8", "12", "4"]),
    ("封箱胶", ["40", "40", "0"]),
    ("棉绳", ["0", "3", "3"]),
    ("标签纸", ["1020", "120", "0"]),
)


@dataclass(frozen=True)
class _Element:
    raw: str = ""
    fits: bool = False
    on: bool | None = None
    disabled: bool = False
    value: str = ""
    left: float = 0
    right: float = 0
    radius: str = ""
    colors: str = ""

    @property
    def text(self):
        return "".join(self.raw.split())


@dataclass
class _View:
    elements: dict[str, _Element]
    fits: bool
    unit: bool
    focus: str
    tokens: dict[str, str]

    def __getitem__(self, name):
        return self.elements.get(name, _Element())

    def rows(self, prefix):
        return [key for key in self.elements if key.startswith(prefix + "-")]

    def color(self, token, expected, target):
        rgb = ", ".join(str(n) for n in bytes.fromhex(expected))
        return self.tokens.get(token) == "#" + expected and f"rgb({rgb})" in self[target].colors


# Capture only observable DOM facts. Vertical scrolling is allowed. Check horizontal
# bounds of the row and its text fragments, including text hidden by ellipsis.
_OBSERVE = r"""
async () => {
    // Allow resize/input handlers to render, then settle CSS transitions without
    // waiting for unrelated animations that may loop forever.
    const frame = () => new Promise(resolve => requestAnimationFrame(resolve));
    await frame();
    for (const animation of document.getAnimations()) {
        if (animation instanceof CSSTransition && animation.playState === 'running') animation.finish();
    }
    await frame();
    const visible = el => el.getClientRects().length && el.checkVisibility({
        checkOpacity: true, checkVisibilityCSS: true
    });
    const inside = r => r.left >= -1 && r.right <= innerWidth + 1;
    function fits(el) {
        const box = el.getBoundingClientRect();
        if (!inside(box) || !box.width || !box.height) return false;
        const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        const range = document.createRange();
        for (let node; node = walker.nextNode();) {
            if (!node.textContent.trim() || !visible(node.parentElement)) continue;
            range.selectNodeContents(node);
            for (const r of range.getClientRects()) {
                if (!inside(r)) return false;
                for (let p = node.parentElement; p; p = p.parentElement) {
                    const style = getComputedStyle(p);
                    const b = p.getBoundingClientRect();
                    if (style.overflowX !== 'visible' && (r.left < b.left-1 || r.right > b.right+1)) return false;
                    if (['clip','hidden'].includes(style.overflowY) && (r.top < b.top-1 || r.bottom > b.bottom+1)) return false;
                }
            }
        }
        return true;
    }
    function colors(el) {
        const s = getComputedStyle(el);
        return [s.color, s.backgroundColor, s.accentColor, s.boxShadow,
            s.borderTopWidth !== '0px' && s.borderTopColor,
            s.outlineWidth !== '0px' && s.outlineColor].join(' ');
    }
    const elements = Object.create(null);
    const duplicate = new Set();
    for (const el of document.querySelectorAll('[data-testid]')) {
        const id = el.dataset.testid;
        if (!visible(el)) continue;
        if (elements[id]) duplicate.add(id);
        const rect = el.getBoundingClientRect();
        const state = el.ariaChecked ?? el.ariaPressed ?? el.ariaCurrent;
        elements[id] = {
            raw: typeof el.innerText === 'string' ? el.innerText : '', fits: fits(el),
            on: el.matches('input[type=checkbox],input[type=radio]') ? el.checked :
                state === 'true' ? true : state === 'false' ? false : null,
            disabled: el.matches(':disabled,[aria-disabled=true]'), value: typeof el.value === 'string' ? el.value : '',
            left: rect.left, right: rect.right, radius: getComputedStyle(el).borderRadius,
            colors: [el, ...el.querySelectorAll('*')].filter(visible).map(colors).join(' ')
        };
    }
    for (const id of duplicate) delete elements[id];
    const root = document.documentElement;
    const tokens = {};
    for (const name of ['accent','paper','action','focus','ink','warning']) {
        tokens[name] = getComputedStyle(root).getPropertyValue('--' + name).trim().toLowerCase();
    }
    elements['@page'] = {colors: colors(root) + ' ' + colors(document.body || root)};
    const active = document.activeElement;
    const focus = active && visible(active) && active.tabIndex >= 0 && !active.matches(':disabled')
        ? active.dataset.testid || '' : '';
    if (focus) {
        const style = getComputedStyle(active);
        elements['@focus'] = {colors: [style.boxShadow,
            style.outlineWidth !== '0px' && style.outlineColor].join(' ')};
    }
    return {elements, tokens, focus, fits: root.scrollWidth <= innerWidth+1,
        unit: (document.body?.innerText || '').includes('件')};
}
"""


def _read(page, size=None):
    if size:
        page.set_viewport_size({"width": size[0], "height": size[1]})
    data = page.evaluate(_OBSERVE)
    data["elements"] = {name: _Element(**item) for name, item in data["elements"].items()}
    return _View(**data)


def _act(page, name, *, key=None, fill=None):
    """Use real input. A missing, disabled or unclickable control fails this step only."""
    from playwright.sync_api import Error

    target = page.get_by_test_id(name)
    try:
        if not target.is_visible() or not target.is_enabled():
            return False
        if key:
            for _ in range(12):
                if target.evaluate("el => el === document.activeElement"):
                    page.keyboard.press(key)
                    return True
                page.keyboard.press("Tab")
            return False
        if fill is not None:
            target.fill(fill)
        else:
            target.click()
        return True
    except Error:
        if page.is_closed():
            raise
        return False


def _list(view, prefix, titles):
    names = [f"{prefix}-{i}" for i in range(1, len(titles) + 1)]
    return (view.fits and view.rows(prefix) == names
            and all(view[k].fits and title in view[k].text for k, title in zip(names, titles)))


def _selected(view, *indices):
    return all(view[f"page-{i}"].on == (i in indices) for i in range(1, 5))


def _count(view, n):
    label = view["count"]
    number = re.search(r"已选(?:择)?[：:]?(\d+)", label.text) or re.search(r"(\d+)", label.text)
    return label.fits and number is not None and number[1] == str(n)


def _album(page, narrow, wide):
    last = page.evaluate("""() => {
        const el = document.querySelector('[data-testid="page-4"]');
        if (!el) return false;
        el.scrollIntoView({block:'center', behavior:'instant'});
        const r = el.getBoundingClientRect();
        const x = (r.left + r.right) / 2;
        return r.height > 2 && r.top >= 0 && r.bottom <= innerHeight &&
            [r.top+1, r.bottom-1].every(y => el.contains(document.elementFromPoint(x,y)));
    }""")
    fourth = _act(page, "page-4")
    second = _act(page, "page-2", key="Space")
    chosen = _read(page)
    opened = _act(page, "preview")
    preview = _read(page)
    text = preview["selection"].text
    back = _act(page, "back")
    returned = _read(page)
    removed = _act(page, "page-4")
    end = _read(page)
    return {
        "窄屏四页顺序及横向边界": _list(narrow, "page", _ALBUM),
        "宽屏四页顺序及横向边界": _list(wide, "page", _ALBUM),
        "末页滚入视野且上下边缘可点": last and narrow["page-4"].fits,
        "纸色与卡片圆角": narrow.color("paper", "fffdf6", "@page") and all(
            narrow[f"page-{i}"].radius == "12px" for i in range(1, 5)),
        "强调色用于预览和选中页": chosen.color("accent", "15594f", "preview")
            and chosen.color("accent", "15594f", "page-2"),
        "初始无选择且预览禁用": _selected(narrow) and narrow["preview"].disabled
            and "预览所选" in narrow["preview"].text,
        "点击第四页和空格选第二页后计数为二": fourth and second and _selected(chosen, 2, 4) and _count(chosen, 2),
        "预览仅按原序列出第二和第四页": opened and preview["selection"].fits
            and chosen["selection"].text != text
            and text.count("老街") == text.count("归途") == 1 and text.index("老街") < text.index("归途")
            and "海边" not in text and _ALBUM[2] not in text,
        "返回保留选择": back and "selection" not in returned.elements
            and _selected(returned, 2, 4) and _count(returned, 2),
        "取消第四页后仅选第二页": removed and returned["page-4"].on is True
            and _selected(end, 2) and _count(end, 1),
    }


def _current(view, i):
    return [k for k in view.rows("message") if view[k].on] == [f"message-{i}"]


def _detail(view, i):
    detail = view["detail"]
    return detail.fits and [s for s in _BODIES if s in detail.text] == [_BODIES[i - 1]]


def _inbox(page, narrow, wide):
    small, large = VIEWPORTS["inbox"]
    clicked = _act(page, "message-2")
    read = _read(page)
    back = _act(page, "back", key="Enter")
    returned = _read(page)
    split = _read(page, large)
    third = _act(page, "message-3", key="Enter")
    changed = _read(page)
    shrunk = _read(page, small)
    restored = _read(page, large)
    first = _act(page, "message-1")
    return {
        "窄屏仅列三条标题且不横向溢出": _list(narrow, "message", _MESSAGES) and "detail" not in narrow.elements,
        "宽屏列表和详情左右并排": _list(wide, "message", _MESSAGES) and wide["detail"].fits and all(
            wide[k].right <= wide["detail"].left for k in wide.rows("message")),
        "点击第二条进入单栏详情": clicked and read.fits and _detail(read, 2) and not read.rows("message"),
        "回车返回列表保留当前项": back and _current(returned, 2) and "detail" not in returned.elements,
        "当前项使用操作色": returned.color("action", "304b89", "message-2"),
        "展开后列表与第二条正文同时可见": _current(split, 2) and _detail(split, 2),
        "回车切换第三条并更新正文": third and not _detail(split, 3) and _current(changed, 3) and _detail(changed, 3),
        "缩窄保留第三条": shrunk.fits and (_detail(shrunk, 3) if "detail" in shrunk.elements else _current(shrunk, 3)),
        "再次展开仍显示第三条": _current(restored, 3) and _detail(restored, 3),
        "点击第一条显示车次": first and not _detail(restored, 1) and _detail(_read(page), 1),
    }


def _tasks_fit(view):
    return (_list(view, "task", [name for name, _ in _TASKS])
            and all(time in view[f"task-{i}"].text and view[f"done-{i}"].fits
                    for i, (_, time) in enumerate(_TASKS, 1)))


def _tasks(page, narrow, wide):
    small, large = VIEWPORTS["tasks"]
    filtered = _act(page, "filter", key="Space")
    toggled = _read(page)
    done = _act(page, "done-1", key="Space")
    hidden = _read(page)
    undo = _act(page, "undo", key="Enter")
    returned = _read(page)
    expanded = _read(page, large)
    shrunk = _read(page, small)
    completed = _act(page, "done-1")
    again = _read(page)
    clear = _act(page, "filter")
    all_tasks = _read(page)
    return {
        "窄窗标题时间及完成控件完整": _tasks_fit(narrow),
        "宽窗标题时间及完成控件完整": _tasks_fit(wide),
        "键盘筛选时使用指定焦点色": toggled.focus == "filter" and toggled.color("focus", "184d98", "@focus"),
        "空格开启未完成筛选": filtered and narrow["filter"].on is False
            and toggled["filter"].on is True and _tasks_fit(toggled),
        "键盘完成后只剩第二项": done and hidden["filter"].on is True and hidden.rows("task") == ["task-2"],
        "首项消失后焦点仍可操作": done and "task-1" not in hidden.elements
            and hidden.focus in ("filter", "undo", "done-2"),
        "出现可操作的撤销": done and "task-1" not in hidden.elements and "撤销" in hidden["undo"].text and undo,
        "撤销后原位恢复未完成项": undo and "task-1" not in hidden.elements
            and _tasks_fit(returned) and returned["done-1"].on is False
            and returned["filter"].on is True,
        "宽窄往返保留筛选和列表": all(v["filter"].on is True and _tasks_fit(v) for v in (expanded, shrunk)),
        "鼠标完成后取消筛选可核对状态": completed and again.rows("task") == ["task-2"] and clear
            and _tasks_fit(all_tasks) and all_tasks["filter"].on is False
            and all_tasks["done-1"].on is True and all_tasks["done-2"].on is False,
    }


def _inventory(view):
    if not view.fits or not view.unit or len(view.rows("item")) != len(_ITEMS):
        return False
    for i, (name, numbers) in enumerate(_ITEMS, 1):
        row = view[f"item-{i}"]
        text = row.raw.replace("1,020", "1020")
        if not row.fits or name not in row.text or re.findall(r"\d+", text) != numbers:
            return False
    return True


def _short(view):
    return (view["filter"].on is True and set(view.rows("item")) == {"item-1", "item-3"}
            and all(_ITEMS[i - 1][0] in view[f"item-{i}"].text for i in (1, 3)))


def _empty(view):
    return (view["query"].value == "胶" and view["filter"].on is True and not view.rows("item")
            and view["empty"].fits and bool(view["empty"].text))


def _stock(page, narrow, wide):
    small, large = VIEWPORTS["stock"]
    toggled = _act(page, "filter", key="Space")
    filtered = _read(page)
    searched = _act(page, "query", fill="胶")
    empty = _read(page)
    expanded = _read(page, large)
    shrunk = _read(page, small)
    cleared = _act(page, "query", fill="")
    restored = _read(page)
    off = _act(page, "filter")
    end = _read(page)
    return {
        "窄屏四行品名数量缺口和单位完整": _inventory(narrow),
        "宽屏四行品名数量缺口和单位完整": _inventory(wide),
        "正文和缺货行使用指定颜色": narrow.color("ink", "20242a", "item-2")
            and narrow.color("warning", "903900", "item-1"),
        "四行显示对应文字状态": all(
            re.search("缺货|短缺|不足|待补|告急|需补" if i in (1, 3) else "正常|充足|达标|足够|满足|有货|充裕",
                      narrow[f"item-{i}"].text) is not None for i in range(1, 5)),
        "空格筛选只显示包装袋和棉绳": toggled and _short(filtered),
        "筛选后总缺口七件": _short(filtered) and filtered["total"].fits
            and re.search(r"(?<!\d)7件", filtered["total"].text) is not None,
        "搜索胶出现空状态": searched and _empty(empty),
        "宽窄往返保留查询和筛选": _empty(expanded) and _empty(shrunk),
        "清空查询仍仅显示缺货": cleared and shrunk["query"].value == "胶" and restored["query"].value == ""
            and _short(restored) and "empty" not in restored.elements,
        "关闭筛选恢复四行": off and restored["filter"].on is True and end["filter"].on is False
            and _inventory(end) and "empty" not in end.elements,
    }


def measure(page, case: str) -> dict[str, bool]:
    """Start on a fresh narrow page. Inspect both initial layouts before any actions."""
    small, large = VIEWPORTS[case]
    narrow = _read(page)
    wide = _read(page, large)
    _read(page, small)
    check = {"album": _album, "inbox": _inbox, "tasks": _tasks, "stock": _stock}
    return check[case](page, narrow, wide)
