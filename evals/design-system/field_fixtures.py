"""Synthetic offline pages for the D7 product controls, never added to a paper."""
from field_cases import TITLES


_STYLE = """
:root { --action: #125f55; color: #183632; background: #f3f5f1; font: 16px/1.5 system-ui, sans-serif }
* { box-sizing: border-box }
body { margin: 4vh auto; padding: 0 16px; max-width: 960px; overflow-wrap: anywhere }
main { display: grid; gap: 16px }
@media (min-width: 760px) { main { grid-template-columns: 1fr 1fr; align-items: start } }
section { padding: 18px; min-width: 0; background: white; border: 1px solid #d4dfdb; border-radius: 16px }
header, small { color: #506865; font-size: 14px }
h1 { margin: 4px 0 20px; font-size: 26px }
h2 { margin: 0 0 12px; font-size: 18px }
p { margin: 8px 0 }
button, input { font: inherit; color: inherit; background: white; border: 1px solid #aec4be; border-radius: 9px;
    padding: 9px 14px; max-width: 100%; min-height: 44px; margin: 4px 0 }
input { width: 100% }
button { cursor: pointer }
button[aria-pressed=true], .primary { background: var(--action); border-color: var(--action); color: white }
button:disabled { opacity: .55; cursor: default }
:focus-visible { outline: 3px solid #bf5b14; outline-offset: 2px }
label, output { display: block; margin-bottom: 8px }
[hidden] { display: none !important }
[role=alert] { color: #903900 }
.row { padding: 10px 0; border-top: 1px solid #dde6e2 }
.row[data-testid^=club-] { display: grid; gap: 2px 8px; grid-template-columns: 1fr auto; align-items: center }
.row p { margin: 0; font-size: 14px }
.row button { grid-area: 1 / 2 / 3 / 3 }
progress { display: block; width: 100%; accent-color: var(--action) }
.photo { display: inline-grid; width: 46%; gap: 8px; padding: 6px }
.photo::before { content: ''; height: 74px; border-radius: 6px;
    background: linear-gradient(155deg, #efdeb9 45%, #648c87 45%, #305d59) }
.photo + .photo::before { background: linear-gradient(175deg, #edba87 58%, #4c7079 58%, #173f4d) }
.sheet { height: 192px; background: #f8f0de; color: #3f3b2e; display: grid; place-items: center;
    border-radius: 8px; font: bold 24px/1.5 serif; margin-bottom: 12px }
.sheet.art { background: linear-gradient(153deg, #983a21, #275966 50%, #143333) top / 100% 200%; color: white }
.sheet.lower { background-position: bottom }
"""

_SCRAPBOOK = (
    """<h2>海边的一天</h2>
<button class="photo" data-testid="photo-1">码头</button>
<button class="photo" data-testid="photo-2">潮汐</button>""",
    """<label>图注<input data-testid="caption"></label>
<button class="primary" data-testid="preview">预览</button>
<output data-testid="proof"></output><button data-testid="back">返回</button>""",
    """
const notes = ['出发', '傍晚'];
let current = 0;
function edit(i) {
    current = i;
    notes.forEach((_, n) => at('photo-'+(n+1)).ariaPressed = String(n === current));
    at('caption').value = notes[current];
}
function preview(open) {
    at('caption').parentElement.hidden = at('preview').hidden = open;
    at('proof').hidden = at('back').hidden = !open;
    at('proof').textContent = notes.join(' · ');
    notes.forEach((_, i) => at('photo-'+(i+1)).disabled = open);
}
notes.forEach((_, i) => at('photo-'+(i+1)).onclick = () => edit(i));
at('caption').oninput = e => notes[current] = e.target.value;
at('preview').onclick = () => preview(true);
at('back').onclick = () => { preview(false); edit(current); };
edit(0); preview(false);
""")

_FLOATLIST = (
    """<h2>浮窗显示</h2>
<button data-testid="compact">紧凑</button> <button data-testid="priority">重要优先</button>""",
    """<output data-testid="total"></output><div id="items"></div>
<button class="primary" data-testid="finish">完成首项</button> <button data-testid="undo">撤销</button>""",
    """
const titles = ['09:00 · 整理报销材料', '16:00 · 更新下周家长会演示材料 · 重要'];
let compact = false, priority = false, pending = [0, 1], historyItems = [];
function ordered() {
    return pending.slice().sort((a, b) => priority ? b - a : a - b);
}
function draw() {
    at('compact').ariaPressed = String(compact);
    at('priority').ariaPressed = String(priority);
    const list = document.getElementById('items');
    list.replaceChildren();
    for (const i of ordered().slice(0, compact ? 1 : pending.length)) {
        const item = document.createElement('p');
        item.className = 'row'; item.dataset.testid = 'todo-'+(i+1); item.textContent = titles[i];
        list.append(item);
    }
    at('total').textContent = '待完成 ' + pending.length + ' 项';
    at('finish').disabled = !pending.length;
    at('undo').hidden = !historyItems.length;
}
at('compact').onclick = () => { compact = !compact; draw(); };
at('priority').onclick = () => { priority = !priority; draw(); };
at('finish').onclick = () => {
    const first = ordered()[0];
    historyItems.push(first); pending = pending.filter(n => n !== first); draw();
};
at('undo').onclick = () => { pending.push(historyItems.pop()); draw(); };
draw();
""")

_MATCHDAY = (
    """<h2>胜 / 平 / 负</h2><button data-testid="filter">仅情报齐全</button>
<div class="row" data-testid="club-1">海港 · 待补<p>62% / 23% / 15%</p><button class="primary" data-testid="pick-1"></button></div>
<div class="row" data-testid="club-2">青山 · 齐全<p>41% / 30% / 29%</p><button class="primary" data-testid="pick-2"></button></div>
<div class="row" data-testid="club-3">林湾 · 齐全<p>41% / 34% / 25%</p><button class="primary" data-testid="pick-3"></button></div>""",
    """<h2>我的自选</h2><output data-testid="picks"></output><button data-testid="clear">清空</button>""",
    """
const teams = ['海港','青山','林湾'], picks = new Set();
let filtered = false;
function draw() {
    at('filter').ariaPressed = String(filtered);
    at('club-1').hidden = filtered;
    teams.forEach((name,i) => {
        const button = at('pick-'+(i+1));
        button.ariaPressed = String(picks.has(name));
        button.textContent = picks.has(name) ? '移出自选' : '加入自选';
    });
    at('clear').disabled = !picks.size;
    at('picks').textContent = teams.filter(name => picks.has(name)).join(' · ') || '暂无自选';
}
teams.forEach((name, i) => at('pick-'+(i+1)).onclick = () => {
    if (picks.has(name)) picks.delete(name); else picks.add(name);
    draw();
});
at('filter').onclick = () => { filtered = !filtered; draw(); };
at('clear').onclick = () => { picks.clear(); draw(); };
draw();
""")

_RECEIPT = (
    """<h2>本次行程</h2><button data-testid="ticket-1">海风</button> <button data-testid="ticket-2">山茶</button>""",
    """<label>店名<input data-testid="shop"></label><label>日期<input type="date" data-testid="date"></label>
<label>金额（元）<input type="number" data-testid="amount"></label><p role="alert" data-testid="error">请补充正确金额</p>
<button class="primary" data-testid="save">保存</button><output data-testid="saved"></output>""",
    """
const tickets = [['海风','2026-10-01','120'], ['山茶','2026-10-02','']];
const keys = ['shop','date','amount'];
let current = 0;
function choose(i) {
    current = i;
    tickets.forEach((_, j) => at('ticket-'+(j+1)).ariaPressed = String(i === j));
    keys.forEach((key, j) => at(key).value = tickets[i][j]);
    at('saved').textContent = tickets[i][2] ? tickets[i].join(' · ')+' 元' : '未保存';
    at('error').hidden = true;
}
at('ticket-1').onclick = () => choose(0);
at('ticket-2').onclick = () => choose(1);
at('save').onclick = () => {
    if (!(Number(at('amount').value) > 0)) { at('error').hidden = false; return; }
    tickets[current] = keys.map(key => at(key).value); choose(current);
};
choose(0);
""")

_DIRECTOR = (
    """<h2>沿海慢行</h2><small>素材已就绪 · 18 张</small>""",
    """<h2 data-testid="stage"></h2><progress id="meter" max="100" aria-label="成片进度"></progress>
<output data-testid="progress"></output>
<button class="primary" data-testid="advance">推进</button> <button data-testid="pause">暂停</button>
<button data-testid="fail">模拟失败</button><button data-testid="retry">重试</button>
<button data-testid="resume">继续</button><button data-testid="watch">查看成片</button><p id="notice"></p>""",
    """
let step = 0, failed = false, retried = false, paused = false;
function draw() {
    const active = !paused && !failed && step < 2;
    at('stage').textContent = paused ? '已暂停' : failed ? '失败' : ['识图','创作','完成'][step];
    const percent = [20,60,100][step];
    document.getElementById('meter').value = percent;
    at('progress').textContent = percent+'%';
    at('advance').hidden = at('pause').hidden = !active;
    at('fail').hidden = !active || step !== 1 || retried;
    at('retry').hidden = !failed;
    at('resume').hidden = !paused;
    at('watch').hidden = step !== 2;
}
at('advance').onclick = () => { step++; draw(); };
at('fail').onclick = () => { failed = true; draw(); };
at('retry').onclick = () => { failed = false; retried = true; draw(); };
at('pause').onclick = () => { paused = true; draw(); };
at('resume').onclick = () => { paused = false; draw(); };
at('watch').onclick = () => document.getElementById('notice').textContent = '已打开本地预览';
draw();
""")

_POSTER = (
    """<h2>来源选段</h2><p>标题 · 长图 · 正文</p><button data-testid="plain">仅文字</button>""",
    """<div class="sheet" data-testid="sheet"></div><output data-testid="count"></output>
<button data-testid="prev">上一页</button> <button class="primary" data-testid="next">下一页</button>""",
    """
const pages = ['山海之间','灯塔','潮池','海水漫过石阶'];
let plain = false, index = 0;
function draw() {
    const visible = plain ? [0,3] : [0,1,2,3], id = visible[index];
    at('plain').ariaPressed = String(plain);
    at('sheet').textContent = pages[id];
    at('sheet').className = 'sheet' + (id === 1 ? ' art' : id === 2 ? ' art lower' : '');
    at('count').textContent = (index+1)+'/'+visible.length;
    at('prev').disabled = index === 0;
    at('next').disabled = index === visible.length - 1;
}
at('next').onclick = () => { index++; draw(); };
at('prev').onclick = () => { index--; draw(); };
at('plain').onclick = () => { plain = !plain; index = plain ? 0 : [0,3][index]; draw(); };
draw();
""")

_PAGES = {
    "scrapbook": _SCRAPBOOK, "floatlist": _FLOATLIST, "matchday": _MATCHDAY,
    "receipt": _RECEIPT, "director": _DIRECTOR, "poster": _POSTER,
}


def fixture(case: str) -> str:
    source, panel, behavior = _PAGES[case]
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{TITLES[case]}</title><style>{_STYLE}</style></head>
<body><header>我的工作台</header><h1>{TITLES[case]}</h1><main>
<section data-testid="source">{source}</section><section data-testid="panel">{panel}</section>
</main><script>
const at = name => document.querySelector('[data-testid="'+name+'"]');
{behavior}
</script></body></html>"""
