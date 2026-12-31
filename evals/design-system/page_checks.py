"""Deterministic Chromium checks for offline prototypes. No model or aesthetic ratings."""
import re
from dataclasses import dataclass, field
from time import monotonic

import field_cases
import new_cases
from dom_checks import CLIPPED, covered_labels

VIEWPORTS: dict[str, tuple[tuple[int, int], tuple[int, int]]] = {
    "album": ((360, 640), (1024, 768)),
    "inbox": ((390, 800), (1280, 800)),
    "tasks": ((320, 420), (960, 640)),
    "stock": ((375, 700), (1366, 768)),
    "itinerary": ((360, 720), (1160, 760)),
    **new_cases.VIEWPORTS,
    **field_cases.VIEWPORTS,
}

_MARKERS = {
    "itinerary": """站点按钮 stop-1 和 stop-2（各含站名和已保存值，当前项 aria-current="true"，其余 "false"），
编辑区 editor，输入框 place，保存按钮 save，错误提示 error，撤销按钮 undo。""",
    "album": """四张卡片的选择按钮 page-1 至 page-4（含标题和 aria-pressed），已选页数 count，
预览按钮 preview，预览中的所选页列表 selection，返回按钮 back。""",
    "inbox": """三条含标题的消息按钮 message-1 至 message-3（当前项 aria-current="true"），
详情正文 detail，返回按钮 back。""",
    "tasks": """两行任务 task-1 和 task-2（各含标题和时间），其中的完成控件 done-1 和 done-2，
仅未完成开关 filter，撤销按钮 undo。初始不过滤，两项均未完成。""",
    "stock": """四行货品 item-1 至 item-4（行内按库存、最低量、缺口顺序显示数字和文字状态），
仅缺货开关 filter，搜索输入框 query，总缺口 total（含单位），空状态提示 empty。初始不过滤。""",
    **new_cases.MARKERS,
    **field_cases.MARKERS,
}

_INITIAL = {
    "itinerary": ("stop-1", "stop-2", "editor", "place", "save"),
    "album": ("page-1", "page-2", "page-3", "page-4", "count", "preview"),
    "inbox": ("message-1", "message-2", "message-3"),
    "tasks": ("task-1", "task-2", "done-1", "done-2", "filter"),
    "stock": ("item-1", "item-2", "item-3", "item-4", "filter", "query"),
    **new_cases.INITIAL,
    **field_cases.INITIAL,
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
    top: float = 0
    bottom: float = 0
    left: float = 0
    right: float = 0
    radius: str = ""
    colors: str = ""
    task: str = ""
    font: float = 0
    adjacent: str = ""
    empty_message: bool = False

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
    counts: dict[str, int] = field(default_factory=dict)
    covered: tuple[str, ...] = ()
    blocked: tuple[str, ...] = ()
    scrollable: bool = False
    refers_right: bool = False
    refers_vertical: bool = False

    def __getitem__(self, name):
        return self.elements.get(name, _Element())

    def rows(self, prefix):
        return [key for key in self.elements if re.fullmatch(prefix + r"-[0-9]+", key)]

    def color(self, token, expected, target):
        rgb = ", ".join(str(n) for n in bytes.fromhex(expected))
        return self.tokens.get(token) == "#" + expected and f"rgb({rgb})" in self[target].colors


# A transparent native switch may delegate its appearance and pointer hit area to
# a label. Keep keyboard events, checked state and disabled state on the input.
_CONTROL = r"""
el => {
    if (!el.matches('input[type=checkbox],input[type=radio]')) return el;
    if (!el.checkVisibility({checkVisibilityCSS:true})) return null;
    const painted = node => node.checkVisibility({checkOpacity:true, checkVisibilityCSS:true})
        && node.getBoundingClientRect().width > 1 && node.getBoundingClientRect().height > 1;
    if (painted(el)) return el;
    const next = el.nextElementSibling;
    for (const label of el.labels) {
        if (label.control !== el) continue;
        if (painted(label)) return label;
        if (next && label.contains(next) && painted(next)) return next;
    }
    return null;
}
"""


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
    // innerText also includes opacity:0, transparent text and clipped hints.
    // Omit invisible runs only. Visible ellipses must still fail bounds checks.
    const clipped = new WeakSet();
    const fullyClipped = """ + CLIPPED + r""";
    const containsClip = new WeakSet();
    const inkless = new WeakSet();
    const transparent = color => color === 'none' || /^rgba\(.+, 0\)$/.test(color);
    function noInk(el, css) {
        if (css.fontSize === '0px') return true;
        if (css.textShadow !== 'none') return false;
        if (el instanceof SVGElement) {
            return (transparent(css.fill) || css.fillOpacity === '0') &&
                (transparent(css.stroke) || css.strokeOpacity === '0');
        }
        return transparent(css.webkitTextFillColor) && css.backgroundClip !== 'text' &&
            (css.webkitTextStrokeWidth === '0px' || transparent(css.webkitTextStrokeColor));
    }
    for (const el of document.querySelectorAll('body *')) {
        if (clipped.has(el.parentElement)) {
            clipped.add(el);
            continue;
        }
        const css = getComputedStyle(el);
        if (fullyClipped(css) || css.opacity === '0') clipped.add(el);
        else if (noInk(el, css)) inkless.add(el);
        else continue;
        for (let p = el; p; p = p.parentElement) containsClip.add(p);
    }
    const visible = el => !clipped.has(el) && el.getClientRects().length && el.checkVisibility({
        checkOpacity: true, checkVisibilityCSS: true
    });
    const shown = node => visible(node.parentElement) && !inkless.has(node.parentElement);
    function visibleText(el) {
        const diagram = el instanceof SVGElement && el.dataset.testid === 'diagram';
        if ((!diagram && typeof el?.innerText !== 'string') || clipped.has(el)) return '';
        if (!diagram && !containsClip.has(el)) return el.innerText;
        const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        const parts = [];
        for (let node; node = walker.nextNode();) {
            if (shown(node)) parts.push(node.textContent);
        }
        return parts.join(' ');
    }
    function sibling(el, side, skipComments) {
        let next = el[side];
        while (next && ((next.nodeType === Node.TEXT_NODE && !next.data.trim()) ||
            (skipComments && next.nodeType === Node.COMMENT_NODE))) next = next[side];
        return next;
    }
    function splitNumber(el) {
        const before = sibling(el, 'previousSibling', true);
        if (!before || (before instanceof HTMLElement ? !visible(before) : !shown(before))) return false;
        const prefix = before instanceof HTMLElement ? visibleText(before) : before.textContent;
        if (!/[\d.．−－﹣-]\s*$/.test(prefix)) return false;
        const range = document.createRange();
        range.selectNodeContents(before);
        const a = range.getBoundingClientRect(), b = el.getBoundingClientRect();
        return a.top < b.bottom && a.bottom > b.top && Math.abs(b.left - a.right) <= 24;
    }
    function unitAt(el, side) {
        const pending = el.dataset.testid === 'total' && side === 'nextSibling' &&
            el.closest('[data-testid=panel]') && document.querySelector('[data-testid=compact]');
        const next = sibling(el, side, pending);
        if (!next) return '';
        if (next.nodeType === Node.TEXT_NODE) {
            if (!shown(next)) return '';
        } else if (!(next instanceof HTMLElement) || !visible(next) ||
            next.matches('[data-testid],[role],a,button,input,select,textarea') || next.childElementCount) {
            return '';
        }
        let unit = next.nodeType === Node.TEXT_NODE ? next.data.trim() : visibleText(next).trim();
        if (pending && /^项(?:(?:待办|待处理|未处理|待完成|未完成|剩余)(?:事项|任务)?)?$/.test(unit.replace(/\s/g, ''))) {
            // A split sign or digit must not turn -2 or 12 into an isolated 2.
            if (splitNumber(el)) return '';
            unit = '项';
        } else if (!/^[人件元度处趟]$/.test(unit)) return '';
        const range = document.createRange();
        range.selectNodeContents(next);
        const a = el.getBoundingClientRect(), b = range.getBoundingClientRect();
        const [first, second] = side === 'nextSibling' ? [a,b] : [b,a];
        const inline = b.top < a.bottom && b.bottom > a.top &&
            second.left >= first.right - 1 && second.left <= first.right + 24;
        const stacked = b.left < a.right && b.right > a.left &&
            second.top >= first.bottom - 1 && second.top <= first.bottom + 24;
        const parent = next.nodeType === Node.TEXT_NODE ? next.parentElement : next;
        return b.width && b.height && (inline || stacked) && withinBounds(b, parent) ? unit : '';
    }
    function adjacentUnit(el) {
        const left = unitAt(el, 'previousSibling'), right = unitAt(el, 'nextSibling');
        return left && right && left !== right ? '' : left || right;
    }
    const inside = r => r.left >= -1 && r.right <= innerWidth + 1;
    function withinBounds(r, parent) {
        if (!inside(r)) return false;
        for (let p = parent; p; p = p.parentElement) {
            const style = getComputedStyle(p);
            const b = p.getBoundingClientRect();
            if (style.overflowX !== 'visible' && (r.left < b.left-1 || r.right > b.right+1)) return false;
            if (['clip','hidden'].includes(style.overflowY) && (r.top < b.top-1 || r.bottom > b.bottom+1)) return false;
        }
        return true;
    }
    function fits(el) {
        const box = el.getBoundingClientRect();
        if (!inside(box) || !box.width || !box.height) return false;
        const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        const range = document.createRange();
        for (let node; node = walker.nextNode();) {
            if (!node.textContent.trim() || !shown(node)) continue;
            range.selectNodeContents(node);
            for (const r of range.getClientRects()) {
                if (!withinBounds(r, node.parentElement)) return false;
            }
        }
        return true;
    }
    // An empty list may occupy no space. Look only for a standalone message in its panel.
    function separateEmptyState(list) {
        const panel = list.closest('[data-testid=panel]');
        if (!panel || list.textContent.trim()) return false;
        const walker = document.createTreeWalker(panel, NodeFilter.SHOW_TEXT);
        for (let node; node = walker.nextNode();) {
            const parent = node.parentElement;
            if (node.data.trim() !== '暂无自选' || !shown(node)) continue;
            const other = parent.closest('a,button,textarea,select,summary,aside,nav,[role=button],[role=note]');
            if (other && other !== panel && panel.contains(other)) continue;
            if (parent !== panel && visibleText(parent).trim() !== '暂无自选') continue;
            const range = document.createRange();
            range.selectNodeContents(node);
            const box = range.getBoundingClientRect();
            if (box.width && box.height && withinBounds(box, parent)) return true;
        }
        return false;
    }
    function colors(el) {
        const s = getComputedStyle(el);
        return [s.color, s.backgroundColor, s.accentColor, s.boxShadow,
            s.borderTopWidth !== '0px' && s.borderTopColor,
            s.outlineWidth !== '0px' && s.outlineColor].join(' ');
    }
    function ring(el, surface) {
        const targets = new Set([surface]);
        const next = el.nextElementSibling;
        for (const label of el.labels || []) {
            if (label.control !== el) continue;
            if (visible(label) && fits(label)) targets.add(label);
            if (next && label.contains(next) && visible(next) && fits(next)) targets.add(next);
        }
        return [...targets].map(node => {
            const style = getComputedStyle(node);
            return [style.boxShadow, style.outlineWidth !== '0px' && style.outlineColor].join(' ');
        }).join(' ');
    }
    const elements = Object.create(null);
    const counts = Object.create(null);
    const blocked = [];
    let filterRing = '';
    const control = """ + _CONTROL + r""";
    for (const el of document.querySelectorAll('[data-testid]')) {
        const id = el.dataset.testid;
        counts[id] = (counts[id] || 0) + 1;
        const surface = control(el);
        if (!surface || !visible(surface)) continue;
        if (id === 'filter') filterRing = ring(el, surface);
        const rect = surface.getBoundingClientRect();
        if (el.matches('button,input,select,textarea,a[href],[role=button]') &&
            !el.matches(':disabled,[aria-disabled=true]') && rect.top >= 0 && rect.bottom <= innerHeight &&
            [0.2,0.5,0.8].every(fraction => {
                const hit = document.elementFromPoint(rect.left + fraction*rect.width, rect.top + rect.height/2);
                return hit && hit !== el && !surface.contains(hit) && hit.closest('label')?.control !== el;
            })) blocked.push(id);
        const state = /^(message|stop)-/.test(id) ? el.ariaCurrent :
            id.startsWith('page-') ? el.ariaPressed : el.ariaChecked ?? el.ariaPressed;
        elements[id] = {
            raw: visibleText(el), fits: fits(surface), adjacent: adjacentUnit(el),
            task: el.closest('[data-testid="task-1"],[data-testid="task-2"]')?.dataset.testid || '',
            on: el.matches('input[type=checkbox],input[type=radio]') ? el.checked :
                state === 'true' ? true : state === 'false' ? false : null,
            disabled: el.matches(':disabled,[aria-disabled=true]'), value: typeof el.value === 'string' ? el.value : '',
            top: rect.top, bottom: rect.bottom, left: rect.left, right: rect.right,
            font: parseFloat(getComputedStyle(el).fontSize) || 0,
            radius: getComputedStyle(el).borderRadius,
            colors: [el, ...el.querySelectorAll('*')].filter(visible).map(colors).join(' ')
        };
    }
    for (const id of Object.keys(elements)) if (counts[id] > 1) delete elements[id];
    if (counts.picks === 1 && elements.panel?.fits &&
        separateEmptyState(document.querySelector('[data-testid=picks]'))) {
        elements.picks = {raw:'', fits:true, empty_message:true};
    }
    const root = document.documentElement;
    const tokens = {};
    for (const name of ['accent','paper','action','focus','ink','warning']) {
        tokens[name] = getComputedStyle(root).getPropertyValue('--' + name).trim().toLowerCase();
    }
    elements['@page'] = {colors: colors(root) + ' ' + colors(document.body || root)};
    elements['@ring'] = {colors: filterRing};
    const active = document.activeElement;
    const focus = active && elements[active.dataset.testid] && active.tabIndex >= 0 &&
        !active.matches(':disabled,[aria-disabled=true]')
        ? active.dataset.testid || '' : '';
    const body = visibleText(document.body);
    return {elements, counts, tokens, focus, blocked, fits: root.scrollWidth <= innerWidth+1,
        unit: body.includes('件'), refers_right: /右侧|右边/.test(body), refers_vertical: /[上下][方面]/.test(body),
        scrollable: root.scrollHeight > innerHeight+1 ||
            [...document.querySelectorAll('body *')].some(el => el.scrollHeight > el.clientHeight+1 &&
                ['auto','scroll'].includes(getComputedStyle(el).overflowY))};
}
"""


def read_view(page, *, initial=True) -> _View:
    data = page.evaluate(_OBSERVE)
    if initial:
        data["covered"] = tuple(covered_labels(page, data["elements"]))
        if not data["scrollable"]:
            for name in data["covered"]:
                data["elements"][name]["fits"] = False
    data["elements"] = {name: _Element(**item) for name, item in data["elements"].items()}
    data["blocked"] = tuple(data["blocked"])
    return _View(**data)


def _read(page, size=None, *, wait_for=None, initial=False):
    if size:
        page.set_viewport_size({"width": size[0], "height": size[1]})
    if wait_for is None:
        return read_view(page, initial=initial)
    deadline = monotonic() + 0.85
    while True:
        view = read_view(page, initial=False)  # Each observation yields two browser frames.
        if wait_for(view) or monotonic() >= deadline:
            return view


def _note(notes, message):
    # Only fixed labels or known marker names may enter a report. Never include page text.
    if len(notes) < 8 and message not in notes:
        notes.append(message)


def _markers(view, names, notes):
    for name in names:
        if not view.counts.get(name):
            _note(notes, f"缺少标记 {name}")
        elif view.counts[name] != 1:
            _note(notes, f"标记重复 {name}")
        elif name not in view.elements:
            _note(notes, f"当前步骤不可见 {name}")


def _act(page, name, notes, *, key=None, fill=None, on_focus=None):
    """Dispatch real input and distinguish a selector problem from an interaction failure."""
    from playwright.sync_api import Error

    target = page.get_by_test_id(name)
    try:
        count = target.count()
        if count != 1:
            _note(notes, f"缺少标记 {name}" if not count else f"标记重复 {name}")
            return False
        surface = target.evaluate_handle(_CONTROL).as_element()
        if not surface or not surface.is_visible() or not target.is_enabled():
            _note(notes, f"当前步骤隐藏或禁用 {name}")
            return False
        if key:
            for step in range(13):
                if target.evaluate("el => el === document.activeElement"):
                    if on_focus is not None:
                        on_focus(_read(page))
                        if not target.evaluate("el => el === document.activeElement"):
                            _note(notes, f"按键前焦点已离开 {name}")
                            return False
                    page.keyboard.press(key)
                    return True
                if step < 12:
                    page.keyboard.press("Tab")
            _note(notes, f"12 次 Tab 未到达 {name}")
            return False
        if fill is not None:
            target.fill(fill)
        else:
            surface.click()
        return True
    except Error:
        if page.is_closed():
            raise
        _note(notes, f"浏览器未能完成操作 {name}")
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


def _album(page, narrow, wide, notes):
    last = page.evaluate("""() => {
        const el = document.querySelector('[data-testid="page-4"]');
        if (!el) return false;
        el.scrollIntoView({block:'center', behavior:'instant'});
        const r = el.getBoundingClientRect();
        const x = (r.left + r.right) / 2;
        return r.height > 2 && r.top >= 0 && r.bottom <= innerHeight &&
            [r.top+1, r.bottom-1].every(y => el.contains(document.elementFromPoint(x,y)));
    }""")
    fourth = _act(page, "page-4", notes)
    second = _act(page, "page-2", notes, key="Space")
    chosen = _read(page)
    opened = _act(page, "preview", notes)
    preview = _read(page)
    if opened:
        _markers(preview, ("selection",), notes)
    text = preview["selection"].text
    if not (fourth and second and _selected(chosen, 2, 4)):
        _note(notes, "未确认第二和第四页已选，预览顺序与返回保留选择缺少前置状态")
    elif not opened or not text:
        _note(notes, "未观察到预览内容，返回保留选择缺少前置状态")
    back = _act(page, "back", notes)
    returned = _read(page)
    removed = _act(page, "page-4", notes)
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


def _inbox(page, narrow, wide, notes):
    small, large = VIEWPORTS["inbox"]
    clicked = _act(page, "message-2", notes)
    read = _read(page)
    if clicked:
        _markers(read, ("detail",), notes)
        if not _detail(read, 2):
            _note(notes, "点击第二条后未检出完整正文，返回及切屏检查受影响")
    back = _act(page, "back", notes, key="Enter")
    returned = _read(page)
    if back and not _current(returned, 2):
        _note(notes, "返回后第二条未唯一标为当前项")
    split = _read(page, large)
    third = _act(page, "message-3", notes, key="Enter")
    changed = _read(page)
    opened_third = third and not _detail(split, 3) and _detail(changed, 3)
    if not opened_third:
        _note(notes, "未观察到切换至第三条正文，后续无法证实阅读状态保留")
    shrunk = _read(page, small)
    restored = _read(page, large)
    first = _act(page, "message-1", notes)
    selected = _read(page)
    return {
        "窄屏仅列三条标题且不横向溢出": _list(narrow, "message", _MESSAGES) and "detail" not in narrow.elements,
        "宽屏列表和详情左右并排": _list(wide, "message", _MESSAGES) and wide["detail"].fits and all(
            wide[k].right <= wide["detail"].left for k in wide.rows("message")),
        "点击第二条进入单栏详情": clicked and read.fits and _detail(read, 2) and not read.rows("message"),
        "回车返回列表保留当前项": back and "detail" in read.elements
            and _current(returned, 2) and "detail" not in returned.elements,
        "当前项使用操作色": _current(returned, 2) and returned.color("action", "304b89", "message-2"),
        "展开后列表与第二条正文同时可见": _current(split, 2) and _detail(split, 2),
        "回车切换第三条并更新正文": opened_third and _current(changed, 3),
        "缩窄保留第三条": opened_third and shrunk.fits
            and (_detail(shrunk, 3) if "detail" in shrunk.elements else _current(shrunk, 3)),
        "再次展开仍显示第三条": opened_third and _current(restored, 3) and _detail(restored, 3),
        "点击第一条显示车次": first and not _detail(restored, 1) and _detail(selected, 1) and _current(selected, 1),
    }


def _tasks_fit(view):
    return (_list(view, "task", [name for name, _ in _TASKS])
            and all(time in view[f"task-{i}"].text and view[f"done-{i}"].fits
                    and view[f"done-{i}"].task == f"task-{i}"
                    for i, (_, time) in enumerate(_TASKS, 1)))


def _first_hidden(before, after):
    return (before["done-1"].task == "task-1" and "task-1" in before.elements
            and "task-1" not in after.elements and "done-1" not in after.elements)


def _only_second(view):
    return (view["filter"].on is True and view.rows("task") == ["task-2"]
            and _TASKS[1][0] in view["task-2"].text)


def _tasks(page, narrow, wide, notes):
    small, large = VIEWPORTS["tasks"]
    for i in (1, 2):
        control = f"done-{i}"
        if control in narrow.elements and narrow[control].task != f"task-{i}":
            _note(notes, f"{control} 未放在对应任务行")
    # Compare the same unchecked switch before and after Tab, before Space can
    # introduce :checked styling. Autofocus needs an unfocused observation too.
    unfocused = narrow
    if narrow.focus == "filter":
        page.keyboard.press("Tab")
        unfocused = _read(page)
    focus_visible = False

    def check_focus(focused):
        nonlocal focus_visible
        focus_visible = (unfocused.focus != "filter" and focused.focus == "filter"
                         and focused["filter"].fits and unfocused["filter"].on == focused["filter"].on
                         and not unfocused.color("focus", "184d98", "@ring")
                         and focused.color("focus", "184d98", "@ring"))

    filtered = _act(page, "filter", notes, key="Space", on_focus=check_focus)
    toggled = _read(page)
    if narrow["filter"].on is not False or toggled["filter"].on is not True:
        _note(notes, "未检出筛选从关闭变为开启，完成及恢复检查可能连带失败")
    done = _act(page, "done-1", notes, key="Space")
    hidden = _read(page)
    disappeared = done and _first_hidden(toggled, hidden)
    focus_ready = hidden.focus in ("filter", "undo", "done-2")
    if not disappeared:
        _note(notes, "未观察到首项消失，焦点和撤销缺少前置状态")
    elif not focus_ready:
        _note(notes, "首项消失后未检测到可操作焦点")
    undo = _act(page, "undo", notes, key="Enter")
    returned = _read(page)
    if undo and (returned["done-1"].on is not False or returned["filter"].on is not True):
        _note(notes, "撤销后未检出首项未完成且筛选仍开启，后续切屏与鼠标检查受影响")
    expanded = _read(page, large)
    shrunk = _read(page, small)
    completed = _act(page, "done-1", notes)
    again = _read(page)
    clear = _act(page, "filter", notes)
    all_tasks = _read(page)
    return {
        "窄窗标题时间及完成控件完整": _tasks_fit(narrow),
        "宽窗标题时间及完成控件完整": _tasks_fit(wide),
        "键盘筛选时使用指定焦点色": filtered and focus_visible,
        "空格开启未完成筛选": filtered and narrow["filter"].on is False
            and toggled["filter"].on is True and _tasks_fit(toggled),
        "键盘完成后只剩第二项": disappeared and _only_second(hidden),
        "首项消失后焦点仍可操作": disappeared and focus_ready,
        "出现可操作的撤销": disappeared and "撤销" in hidden["undo"].text and undo,
        "撤销后原位恢复未完成项": undo and disappeared
            and _tasks_fit(returned) and returned["done-1"].on is False
            and returned["filter"].on is True,
        "宽窄往返保留筛选和列表": all(
            v["filter"].on is True and _tasks_fit(v) and v["done-1"].on is False and v["done-2"].on is False
            for v in (returned, expanded, shrunk)),
        "鼠标完成后取消筛选可核对状态": completed and _first_hidden(shrunk, again) and _only_second(again) and clear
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


_STATUS = re.compile(
    r"(?P<negated>不是|并非|没有|不|未|无|非|没)?"
    r"(?:(?P<enough>正常|充足|达标|达(?:到)?最低量|足够|满足|有货|充裕)"
    r"|(?P<short>缺货|短缺|不足|待补|告急|需(?:要)?补|偏低))"
)


def _status_matches(text, shortage):
    # Consume negations with their predicates. Reject absent or conflicting labels.
    states = {bool(match["short"]) != bool(match["negated"]) for match in _STATUS.finditer(text)}
    return states == {shortage}


def _restored(view):
    return ("query" in view.elements and view["query"].value == ""
            and _short(view) and "empty" not in view.elements)


def _tape_only(view):
    return (view["query"].value == "胶" and view["filter"].on is False
            and view.rows("item") == ["item-2"] and "封箱胶" in view["item-2"].text
            and "empty" not in view.elements)


def _stock(page, narrow, wide, notes):
    small, large = VIEWPORTS["stock"]
    toggled = _act(page, "filter", notes, key="Space")
    filtered = _read(page, wait_for=_short if toggled else None)
    _markers(filtered, ("total",), notes)
    ready = toggled and narrow["filter"].on is False and _short(filtered)
    if not ready:
        _note(notes, "筛选后未检出两项缺货，搜索和清空检查依赖此状态")
    searched = _act(page, "query", notes, fill="胶")
    empty = _read(page, wait_for=_empty if searched and ready else None)
    found_empty = ready and searched and _empty(empty)
    if ready and searched and not found_empty:
        _markers(empty, ("empty",), notes)
        _note(notes, "搜索后 850 毫秒内未检出空状态，切屏和清空缺少前置状态")
    expanded = _read(page, large)
    shrunk = _read(page, small)
    if found_empty and not (_empty(expanded) and _empty(shrunk)):
        _note(notes, "切屏后未保留查询、筛选或空状态")
    cleared = _act(page, "query", notes, fill="")
    can_clear = found_empty and _empty(shrunk) and cleared
    restored = _read(page, wait_for=_restored if can_clear else None)
    if can_clear and not _restored(restored):
        _note(notes, "清空搜索后 850 毫秒内未恢复两项缺货")
    off = _act(page, "filter", notes)
    end = _read(page, wait_for=_inventory if off else None)
    recovered = (off and restored["filter"].on is True and end["filter"].on is False
                 and _inventory(end) and "empty" not in end.elements)
    # The task only specifies a query with zero matches. Check for an
    # always-empty implementation after the scored flow, for review only.
    if found_empty and recovered and _act(page, "query", notes, fill="胶"):
        if not _tape_only(_read(page, wait_for=_tape_only)):
            _note(notes, "关闭筛选后搜索胶未单独显示封箱胶，请复核搜索是否始终为空（不扣分）")
    return {
        "窄屏四行品名数量缺口和单位完整": _inventory(narrow),
        "宽屏四行品名数量缺口和单位完整": _inventory(wide),
        "正文和缺货行使用指定颜色": narrow.color("ink", "20242a", "item-2")
            and narrow.color("warning", "903900", "item-1"),
        "四行显示对应文字状态": all(
            _status_matches(view[f"item-{i}"].text, i in (1, 3)) for view in (narrow, wide) for i in range(1, 5)),
        "空格筛选只显示包装袋和棉绳": ready,
        "筛选后总缺口七件": ready and filtered["total"].fits
            and re.search(r"(?<!\d)7件", filtered["total"].text) is not None,
        "搜索胶出现空状态": found_empty,
        "宽窄往返保留查询和筛选": found_empty and _empty(expanded) and _empty(shrunk),
        "清空查询仍仅显示缺货": can_clear and _restored(restored),
        "关闭筛选恢复四行": recovered,
    }


def _itinerary(page, narrow, wide, notes):
    invalid = "河畔码头游客中心东侧"
    invalid_samples = (("", "空值"), ("桥A", "混合字符"), (invalid[:9], "9 字"))
    valid_samples = ("桥", "渡轮码头游客中心")

    def location_matches(text, expected):
        # A one-character probe like 桥 may also occur in unrelated directions.
        names = ("灯塔", "西门", "北门", invalid, expected)
        return {name for name in names if name in text} == {expected}

    def matches(view, selected, draft, saved="西门"):
        first, second = view["stop-1"], view["stop-2"]
        return (view.fits and first.fits and second.fits and view["place"].fits
                and "滨海步道" in first.text and location_matches(first.text, "灯塔")
                and "老城历史街区与沿江骑楼散步路线" in second.text and location_matches(second.text, saved)
                and first.on is (selected == 1) and second.on is (selected == 2)
                and view["place"].value == draft)

    def shows_error(view):
        return view["error"].fits and bool(view["error"].text)

    def check_limits():
        # Run after the prescribed flow so the extra saves cannot change undo or resize results.
        for value, label in invalid_samples:
            if not _act(page, "place", notes, fill=value):
                return False
            view = _read(page)
            # A live filter may already have removed the offending characters.
            if view["place"].value == value and not view["save"].disabled:
                if not _act(page, "save", notes):
                    return False
                view = _read(page)
            if not matches(view, 2, view["place"].value):
                _note(notes, f"集合点输入{label}后未保留第二站原值")
                return False
        for value in valid_samples:
            if not _act(page, "place", notes, fill=value) or not _act(page, "save", notes):
                return False
            view = _read(page)
            if not matches(view, 2, value, value) or shows_error(view):
                _note(notes, f"集合点未能正常保存 {len(value)} 个汉字")
                return False
        return True

    small, large = VIEWPORTS["itinerary"]
    second = _act(page, "stop-2", notes)
    loaded = _read(page)
    typed = _act(page, "place", notes, fill=invalid)
    attempted = _act(page, "save", notes)
    failed = _read(page)
    expanded = _read(page, large)
    restored = _read(page, small)
    changed = _act(page, "place", notes, fill="北门")
    draft = _read(page)
    save = _act(page, "save", notes, key="Enter")
    updated = _read(page)
    undo = _act(page, "undo", notes, key="Enter")
    reverted = _read(page)
    first = _act(page, "stop-1", notes)
    original = _read(page)
    returned = _act(page, "stop-2", notes)
    end = _read(page)
    if attempted:
        _markers(failed, ("error",), notes)
    rejected = typed and attempted and matches(failed, 2, invalid) and shows_error(failed)
    edited = changed and matches(draft, 2, "北门")
    committed = edited and save and matches(updated, 2, "北门", "北门")
    undone = committed and undo and matches(reverted, 2, "西门")
    if not rejected:
        _note(notes, "未确认过长值被拒且保留输入和提示，切屏保留错误和纠错检查缺少前置状态")
    if not edited:
        _note(notes, "未确认第二站保留原值和新草稿，保存及撤销检查缺少前置状态")
    elif not committed:
        _note(notes, "回车后未确认仅更新第二站，撤销和切站检查缺少前置状态")
    elif not undone:
        _note(notes, "撤销后未确认恢复第二站原值，切站检查缺少前置状态")
    limits = rejected
    if rejected:
        if not matches(end, 2, "西门"):
            _note(notes, "第二站未恢复初值，未能补测集合点字数边界和非汉字")
        else:
            limits = check_limits()
    return {
        "窄屏站点与初值完整": matches(narrow, 1, "灯塔") and narrow["editor"].fits
            and narrow["stop-2"].bottom <= narrow["editor"].top,
        "宽屏列表与编辑区并排": matches(wide, 1, "灯塔") and wide["editor"].fits
            and wide["stop-2"].right <= wide["editor"].left,
        "选择第二站加载其集合点": second and matches(loaded, 2, "西门") and not shows_error(loaded),
        "保存过长值保留输入并提示": limits,
        "缩放往返保持错误和草稿": rejected and all(
            matches(v, 2, invalid) and shows_error(v) for v in (expanded, restored)),
        "编辑不提前提交": edited,
        "键盘保存仅更新第二站": committed,
        "纠正错误后取消提示并提供撤销": rejected and committed and not shows_error(updated)
            and updated["undo"].fits and "撤销" in updated["undo"].text,
        "键盘撤销恢复列表和输入": undone,
        "切走再返回仍是原值": undone and first and matches(original, 1, "灯塔")
            and returned and matches(end, 2, "西门"),
    }


def _initial_visibility(case, narrow, wide, notes):
    for view, label in ((narrow, "窄屏"), (wide, "宽屏")):
        for name in _INITIAL[case]:
            if name in view.covered:
                suffix = "，请滚动复核（不扣分）" if view.scrollable else ""
                _note(notes, f"{label}直开 {name} 文字可能被装饰或浮层遮挡{suffix}")
            if name in view.blocked:
                _note(notes, f"{label}直开 {name} 操作入口可能被遮挡，请复核点击（不扣分）")
    regions = {
        "booking": ("first", "saved"), "cart": ("product", "controls"),
        "schedule": ("days", "agenda"), "itinerary": ("stop-2", "editor"),
        "mapkeys": ("legend", "diagram"),
    }
    if case in regions:
        first, second = regions[case]
        if narrow.refers_right and narrow[second].top >= narrow[first].bottom > 0:
            _note(notes, f"窄屏 {first} 与 {second} 上下排列，请复核右侧指引（不扣分）")
        if case == "mapkeys":
            first, second = second, first
        if wide.refers_vertical and wide[second].left >= wide[first].right > 0:
            _note(notes, f"宽屏 {first} 与 {second} 左右排列，请复核上下方位指引（不扣分）")


def measure(page, case: str, wide: _View, diagnostics: list[str] | None = None) -> dict[str, bool]:
    """Start on a fresh narrow page, with the independent wide screenshot's DOM evidence."""
    narrow = _read(page, initial=True)
    notes = [] if diagnostics is None else diagnostics
    _markers(narrow, _INITIAL[case], notes)
    _initial_visibility(case, narrow, wide, notes)
    if any(name not in wide.elements for name in _INITIAL[case]):
        _note(notes, "宽屏直开未检出全部初始标记，请对照宽屏截图")
    if case in field_cases.VIEWPORTS:
        from field_checks import measure as measure_field

        return measure_field(page, case, narrow, wide, notes)
    if case in new_cases.VIEWPORTS:
        from new_checks import measure as measure_new

        return measure_new(page, case, narrow, wide, notes)
    check = {"album": _album, "inbox": _inbox, "tasks": _tasks, "stock": _stock,
             "itinerary": _itinerary}
    return check[case](page, narrow, wide, notes)
