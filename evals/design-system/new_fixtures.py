"""Synthetic positive controls for D5. Kept out of generated prompts."""
from new_cases import TITLES


_STYLE = """
:root { --warning: #903900; color: #102f33; font: 16px/1.6 system-ui, sans-serif; background: #f6f8f5 }
body { margin: 2rem auto; padding: 0 1rem; max-width: 850px; overflow-wrap: anywhere }
main { background: white; padding: 1rem; border: 1px solid #c7d6d5; border-radius: 1rem }
h1, h2 { margin: 0 0 1rem }
button, input { font: inherit; color: inherit; box-sizing: border-box; max-width: 100%; border: 1px solid #9fb5b4;
    border-radius: .5rem; padding: .6rem; margin: .25rem 0 }
button { background: #e6f1ef }
button:disabled { opacity: .55 }
button[aria-pressed=true] { color: white; background: #125c55 }
:focus-visible { outline: 3px solid #b95610; outline-offset: 1px }
label, output { display: block }
output { margin: 1rem 0; font-weight: 700 }
[hidden] { display: none !important }
[role=alert] { color: var(--warning) }
.grid { display: grid; gap: 1rem }
@media (min-width: 760px) {
  .grid { grid-template-columns: 1fr 1fr }
  .map [data-testid=legend] { grid-area: 1 / 2 }
}
"""


def _choices(case):
    names, descriptions, extra = {
        "library": (["山谷来信", "远洋航海图与港口沿革", "木版年画"],
                    ["山谷来信 5月8日", "远洋航海图与港口沿革 5月12日", "木版年画 5月17日"],
                    '<button data-testid="renew">续借</button>'),
        "routes": (["海岛线", "夜航线", "观鸟线"], ["东港至灯塔", "南湾至古桥", "西堤至沙洲"],
                   '<button data-testid="reverse">换向</button>'),
        "faq": (["开放时间", "团体预约如何调整参观人数", "寄存地点"],
                ["周二至周日", "提前两天", "北门服务台"], ""),
    }[case]
    choices = " ".join(f'<button data-testid="choice-{i}">{name}</button>' for i, name in enumerate(names, 1))
    return choices + '<p data-testid="panel"></p>' + extra, f"const info = {descriptions};" + """
const items = [...document.querySelectorAll('[data-testid^=choice-]')];
let current = topic === 'faq' ? -1 : 0, renewed = false;
function draw() {
    items.forEach((button, i) => button.ariaPressed = String(i === current));
    get('panel').hidden = current < 0;
    get('panel').textContent = info[current] || '';
    if (get('renew')) get('renew').disabled = current !== 1 || renewed;
}
items.forEach((item, i) => item.onclick = () => {
    current = topic === 'faq' && current === i ? -1 : i;
    draw();
});
if (get('renew')) get('renew').onclick = () => {
    info[1] = info[1].replace('12日', '26日'); renewed = true; draw();
};
if (get('reverse')) get('reverse').onclick = () => {
    info[current] = info[current].split('至').reverse().join('至'); draw();
};
draw();
"""


def _table(case):
    mode, label = {"expenses": ("人均", "仅交通"), "trains": ("时间排序", "仅直达"),
                   "energy": ("切换日期", "超过10度")}[case]
    return f"""<button data-testid="mode">{mode}</button>
<label><input type="checkbox" data-testid="filter"> {label}</label>
<div id="rows"></div><output data-testid="total"></output>""", """
let alternate = false;
function draw() {
    const only = get('filter').checked;
    get('mode').ariaPressed = String(alternate);
    const host = document.querySelector('#rows');
    host.replaceChildren();
    function row(id, text) {
        const el = document.createElement('p');
        el.dataset.testid = 'row-' + id; el.textContent = text;
        host.append(el);
    }
    if (topic === 'expenses') {
        const n = alternate ? 3 : 1;
        row(1, '公交（交通） ' + 9/n + ' 元');
        if (!only) row(2, '茶点（餐饮） ' + 15/n + ' 元');
        row(3, '渡船（交通） ' + 42/n + ' 元');
        get('total').textContent = '合计 ' + (only ? 51 : 66)/n + ' 元';
    } else if (topic === 'trains') {
        const times = ['湖畔号 12:40 直达', '跨江号 08:25 换乘', '山城号 09:05 直达'];
        for (const i of alternate ? [2,3,1] : [1,2,3]) if (!only || i !== 2) row(i, times[i-1]);
        get('total').textContent = '共 ' + host.childElementCount + ' 趟';
    } else {
        get('mode').textContent = alternate ? '昨日 · 切换至今日' : '今日 · 切换至昨日';
        let sum = 0;
        (alternate ? [9,14,11] : [12,10,8]).forEach((n, i) => {
            if (only && n <= 10) return;
            row(i+1, ['展厅','库房','走廊'][i] + ' ' + n + ' 度' + (n > 10 ? ' 超标' : ''));
            sum += n;
        });
        get('total').textContent = '共 ' + sum + ' 度';
    }
}
get('mode').onclick = () => { alternate = !alternate; draw(); };
get('filter').onchange = draw;
draw();
"""


def _form(case):
    fields, warning = {
        "signup": ([("人数", "2")], "人数应为 1 至 8 的整数"),
        "booking": ([("入住", "2027-06-12"), ("退房", "2027-06-15")], "退房日期要晚于入住日期"),
        "quota": ([("甲", "60"), ("乙", "40")], "名额总和须为 100，各项须为非负整数"),
    }[case]
    inputs = "".join(f'<label>{label}<br><input data-testid="{name}" value="{value}"></label>'
                     for name, (label, value) in zip(("first", "second"), fields))
    return f"""<form><div class="grid">{inputs}</div>
<p hidden role="alert" data-testid="error">{warning}</p>
<button data-testid="save">保存</button> <button type="button" data-testid="reset">还原</button></form>
<output data-testid="saved"></output>""", r"""
const fields = Array.from(document.querySelectorAll('input'));
let saved = fields.map(input => input.value);
function draw() {
    get('saved').textContent = '已保存 · ' + saved.join(' / ') + (topic === 'signup' ? ' 人' : '');
    get('error').hidden = true;
}
function valid(values) {
    if (topic === 'booking') return values.every(v => /^\d{4}-\d\d-\d\d$/.test(v)
        && !Number.isNaN(Date.parse(v)) && new Date(v).toISOString().slice(0,10) === v) && values[1] > values[0];
    if (!values.every(v => /^\d+$/.test(v))) return false;
    const [a, b] = values.map(Number);
    return topic === 'signup' ? a >= 1 && a <= 8 : a + b === 100;
}
document.querySelector('form').onsubmit = event => {
    event.preventDefault();
    const values = fields.map(input => input.value);
    if (!valid(values)) { get('error').hidden = false; return; }
    saved = values; draw();
};
get('reset').onclick = () => { fields.forEach((input,i) => input.value = saved[i]); draw(); };
draw();
"""


_PAGES = {
    "cart": ("""
<div class="grid">
  <div data-testid="product">山间步道纪念徽章 · 13 元</div>
  <div data-testid="controls"><button data-testid="minus">减</button> <span data-testid="count"></span>
    <button data-testid="plus">加</button><output data-testid="total"></output></div>
</div>""", """
let quantity = 1;
function draw() {
    get('minus').disabled = quantity === 1; get('plus').disabled = quantity === 3;
    get('count').textContent = quantity + ' 件'; get('total').textContent = quantity * 13 + ' 元';
}
get('minus').onclick = () => { quantity--; draw(); };
get('plus').onclick = () => { quantity++; draw(); };
draw();
"""),
    "schedule": ("""
<div class="grid">
  <nav data-testid="days"><button data-testid="sat">周六</button> <button data-testid="sun">周日</button>
  <label><input data-testid="filter" type="checkbox"> 仅已订</label></nav>
  <section data-testid="agenda"></section>
</div>""", """
let day = 'sat';
function draw() {
    const only = get('filter').checked;
    for (const d of ['sat', 'sun']) get(d).ariaPressed = String(d === day);
    get('agenda').textContent = day === 'sat' ? '手作课（已订）' + (only ? '' : ' · 电影（可订）')
        : only ? '暂无预约' : '讲座（可订）';
}
for (const d of ['sat','sun']) get(d).onclick = () => { day = d; draw(); };
get('filter').onchange = draw;
draw();
"""),
    "mapkeys": ("""
<div class="grid map">
  <section data-testid="legend">
    <label><input type="checkbox" data-testid="water" checked> 水源</label>
    <label><input type="checkbox" data-testid="rest" checked> 驿站</label>
  </section>
  <div><div data-testid="diagram" style="background:#ebf5ef;padding:1em">
    <p id="north">● 北泉</p><p id="east" style="text-align:right">▲ 松亭</p><p id="south">● 南泉</p>
    <p id="none">未选图层</p>
  </div><output data-testid="count"></output></div>
</div>""", """
function draw() {
    const wet = get('water').checked, stop = get('rest').checked;
    for (const id of ['north','south']) document.getElementById(id).hidden = !wet;
    document.getElementById('east').hidden = !stop;
    document.getElementById('none').hidden = wet || stop;
    get('count').textContent = ((wet ? 2 : 0) + Number(stop)) + ' 处';
}
get('water').onchange = get('rest').onchange = draw;
draw();
"""),
    "reader": ("""
<h2 data-testid="title">灯塔值班记</h2>
<p data-testid="body">潮水退去以后，石阶尽头露出一枚小小的铜扣。</p>
<button data-testid="enlarge">放大</button> <button data-testid="reset" disabled>还原</button>""", """
function zoom(large) {
    get('body').style.fontSize = large ? '20px' : '16px';
    get('enlarge').disabled = large; get('reset').disabled = !large;
}
get('enlarge').onclick = () => zoom(true);
get('reset').onclick = () => zoom(false);
"""),
    "edition": ("""
<h2 data-testid="title">灯下</h2>
<button data-testid="swap">切换语言</button> <label><input type="checkbox" data-testid="dual"> 双语</label>
<div class="grid"><p data-testid="zh">门前的灯亮了。</p><p data-testid="en" lang="en" hidden>The porch light is on.</p></div>""", """
let lang = 'zh';
function draw() {
    for (const key of ['zh','en']) get(key).hidden = key !== lang && !get('dual').checked;
    get(lang).parentNode.prepend(get(lang));
}
get('swap').onclick = () => { lang = lang === 'zh' ? 'en' : 'zh'; draw(); };
get('dual').onchange = draw;
"""),
    "exhibit": ("""
<h2 data-testid="title"></h2><p data-testid="material"></p>
<button data-testid="prev">上一张</button> <span data-testid="count"></span> <button data-testid="next">下一张</button>""", """
let current = 0;
function draw() {
    get('title').textContent = ['风帆', '旧城墙上的雨水刻度', '回声'][current];
    get('material').textContent = ['棉线与木片','青砖与石灰','黄铜'][current];
    get('count').textContent = (current + 1) + '/3';
    get('prev').disabled = current === 0; get('next').disabled = current === 2;
}
get('prev').onclick = () => { current--; draw(); };
get('next').onclick = () => { current++; draw(); };
draw();
"""),
}


def fixture(case: str) -> str:
    if case in ("library", "routes", "faq"):
        body, script = _choices(case)
    elif case in ("expenses", "trains", "energy"):
        body, script = _table(case)
    elif case in ("signup", "booking", "quota"):
        body, script = _form(case)
    else:
        body, script = _PAGES[case]
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>{TITLES[case]}</title><style>{_STYLE}</style>
<main><h1>{TITLES[case]}</h1>{body}</main>
<script>
const topic = '{case}', get = id => document.querySelector('[data-testid="' + id + '"]');
{script}
</script></html>"""
