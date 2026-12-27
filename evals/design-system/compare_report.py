"""Render paired automatic scores and local screenshots without loading submissions."""
import csv
from html import escape
from itertools import groupby
import json
from operator import itemgetter
from pathlib import Path
import re

from trial import ARMS


CASES = {"album": "相册选页", "inbox": "旅行收件箱", "tasks": "待办浮窗", "stock": "仓库盘点"}
STATUS = {"rated": "有效", "invalid": "无效", "missing": "缺测"}
VIEWPORTS = {"narrow": "窄屏", "wide": "宽屏"}


def _paths(key):
    return {size: f"shots/{key}-{size}.png" for size in VIEWPORTS}


def _group(rows):
    models = {}
    ids = set()
    for row in sorted(rows, key=itemgetter("model", "case", "repeat", "arm")):
        key = row["id"]
        if key in ids or not re.fullmatch("[0-9a-f]{16}", key):
            raise ValueError("匿名编号无效或重复")
        ids.add(key)
        allowed = set(_paths(key).values())
        if not allowed.issuperset(row["screenshots"]):
            raise ValueError(f"{key} 的截图路径无效")
        groups = models.setdefault(row["model"], {})
        group = groups.setdefault((row["case"], row["repeat"]), {})
        if row["arm"] in group:
            raise ValueError(f"{key} 的组别重复")
        group[row["arm"]] = row
    for groups in models.values():
        for group in groups.values():
            if group.keys() != set(ARMS):
                raise ValueError("每题每轮须列出 A、B、C 三组，缺卷标记 missing")
    return models


def _paired(group):
    return all(row["points"] is not None for row in group.values())


def _summarize(groups):
    paired = [group for group in groups.values() if _paired(group)]
    # A usage metric is comparable only if all three arms have it for every included task.
    complete = {
        field: bool(paired) and all(row[field] is not None for group in paired for row in group.values())
        for field in ("tokens", "seconds")
    }
    arms = {}
    for arm in ARMS:
        statuses = [group[arm]["status"] for group in groups.values()]
        points = sum(group[arm]["points"] for group in paired) if paired else None
        diffs = [group[arm]["points"] - group["B"]["points"] for group in paired if arm != "B"]
        arms[arm] = {
            **{status: statuses.count(status) for status in STATUS},
            "points": points,
            "mean_points": points / len(paired) if paired else None,
            "delta_vs_b": sum(diffs) / len(diffs) if diffs else None,
            "wins": sum(d > 0 for d in diffs) if diffs else None,
            "ties": diffs.count(0) if diffs else None,
            "losses": sum(d < 0 for d in diffs) if diffs else None,
            **{field: sum(group[arm][field] for group in paired) if known else None
               for field, known in complete.items()},
        }
    return {"planned": len(groups), "paired": len(paired), "arms": arms}


def _csv_value(value):
    if isinstance(value, str) and re.match(r"[\s\ufeff\x00]*[=+@＝＋－＠-]", value):
        return "'" + value
    return value


def _write_csv(path, models):
    fields = ("id", "model", "case", "repeat", "arm", "status", "points", "tokens", "seconds", "reason")
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([*fields, "paired", "checks", *VIEWPORTS])
        for groups in models.values():
            for group in groups.values():
                for row in group.values():
                    shots = _paths(row["id"]).values()
                    writer.writerow([
                        *(_csv_value(row[name]) for name in fields),
                        _paired(group), json.dumps(row["checks"], ensure_ascii=False),
                        *(shot if shot in row["screenshots"] else "" for shot in shots),
                    ])


def _number(value, spec="d"):
    return "—" if value is None else format(value, spec)


def _table(model, stats, index):
    def record(arm):
        if arm["wins"] is None:
            return "—"
        return f'{arm["wins"]} / {arm["ties"]} / {arm["losses"]}'

    planned, paired = stats["planned"], stats["paired"]
    headers = "".join(f'<th scope="col">{arm} 组</th>' for arm in ARMS)
    table = [
        f'<h2>{escape(model)}</h2><p>完整配对 {paired} / {planned}　<a href="#samples-{index}">逐题查看 ↓</a></p>',
        f'<table><thead><tr><th scope="col">指标</th>{headers}</tr></thead><tbody>',
    ]
    metrics = {
        "有效 / 计划": lambda a: f'{a["rated"]} / {planned}',
        "无效": lambda a: a["invalid"],
        "缺测": lambda a: a["missing"],
        "总分": lambda a: _number(a["points"]),
        "均分 / 10": lambda a: _number(a["mean_points"], ".2f"),
        "均分差（对 B）": lambda a: _number(a["delta_vs_b"], "+.2f"),
        "胜 / 平 / 负（对 B）": record,
        "总耗时（秒）": lambda a: _number(a["seconds"], ",.2f"),
        "总 tokens": lambda a: _number(a["tokens"], ","),
    }
    for label, metric in metrics.items():
        cells = "".join(f"<td>{metric(stats['arms'][arm])}</td>" for arm in ARMS)
        table.append(f'<tr><th scope="row">{label}</th>{cells}</tr>')
    return "".join(table) + "</tbody></table>"


def _screenshots(row):
    figures = []
    for size, path in _paths(row["id"]).items():
        label = VIEWPORTS[size]
        if path in row["screenshots"]:
            figures.append(f'<a href="{path}">{label}原图'
                           f'<img loading="lazy" src="{path}" alt="{row["id"]} {label}截图"></a>')
        else:
            figures.append(f"<span>无{label}截图</span>")
    return "".join(figures)


def _blind(rows):
    page = [HEAD, "<main><h1>匿名截图</h1>"]
    by_id = sorted(rows, key=itemgetter("case", "id"))
    for case, items in groupby(by_id, key=itemgetter("case")):
        page.append(f'<h2>{CASES[case]}</h2><div class="samples">')
        for row in items:
            page.append(f'<article><code>{row["id"]}</code>{_screenshots(row)}</article>')
        page.append("</div>")
    return "".join(page) + "</main></body></html>\n"


def _sample(row):
    arm, status = row["arm"], row["status"]
    score = _number(row["points"])
    info = [
        f'<h3>{arm} 组 · {STATUS[status]}　{score} / 10</h3><code>{row["id"]}</code>',
        f'<p>{_number(row["seconds"], ".2f")} 秒　{_number(row["tokens"], ",")} tokens</p>',
    ]
    if row["reason"]:
        info.append(f'<p>{escape(row["reason"])}</p>')
    failed = [escape(name) for name, passed in row["checks"].items() if not passed]
    if failed:
        info.append("<strong>未通过</strong><ul>" + "".join(f"<li>{name}</li>" for name in failed) + "</ul>")
    return f'<article><div>{"".join(info)}</div>{_screenshots(row)}</article>'


def _details(model, groups, index):
    sections = [f'<h2 id="samples-{index}">{escape(model)} · 逐题对照</h2>']
    for (case, repeat), group in groups.items():
        scores = "　".join(f'{arm} {_number(row["points"])}' for arm, row in group.items())
        outcome = "已配对" if _paired(group) else "缺测，整轮该题排除"
        samples = "".join(_sample(row) for row in group.values())
        sections.append(
            f'<details><summary>{CASES[case]} · 第 {repeat:d} 轮　{outcome}<span>{scores}</span></summary>'
            f'<div class="samples">{samples}</div></details>'
        )
    return "".join(sections) + '<p><a href="#top">返回汇总 ↑</a></p>'


HEAD = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'unsafe-inline'">
<title>设计盲测</title>
<style>
*{box-sizing:border-box}
body{margin:auto;max-width:1180px;padding:2rem;background:#fbfaf6;color:#202d2d;
font:1rem/1.6 system-ui,sans-serif;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
h1,h2,h3,p{margin:0 0 .6rem}h2{font-size:1.3rem}h3{font-size:1.05rem}
a,summary,strong{color:#075d53}a{text-underline-offset:.2em}a:focus-visible,summary:focus-visible{outline:3px solid #3080ad}
.tables,.samples{display:grid;gap:1rem}.tables{grid-template-columns:repeat(auto-fit,minmax(min(100%,28rem),1fr))}
section,details,article{border:1px solid #d7dcd7;border-radius:10px;background:white;padding:1rem}
.tables,main>h2{margin-top:1.75rem}table{border-collapse:collapse;width:100%;table-layout:fixed}
th,td{padding:.4rem;text-align:right;border-bottom:1px solid #dee4df}
th:first-child{width:34%;text-align:left}td:last-child,th:last-child{background:#edf6f1}
details{padding:0;margin-bottom:.6rem}summary{cursor:pointer;padding:1rem;font-weight:600}
summary span{float:right}.samples{grid-template-columns:repeat(3,minmax(0,1fr));padding:0 1rem 1rem}
article{display:grid;grid-row:span 3;grid-template-rows:subgrid;grid-template-columns:minmax(0,1fr)}
img{display:block;max-width:100%;max-height:26rem;margin:.5rem auto 0;border:1px solid #d7dcd7}
code,article span{color:#55605e}ul{margin:0;padding-left:1.3rem}
@media(max-width:46rem){
body{padding:1rem}h1{font-size:1.6rem}.samples{grid-template-columns:1fr}summary span{float:none;display:block}
table{font-size:.875rem}section,.samples,summary,article{padding:.65rem}th,td{padding:.4rem .12rem}
}
</style></head><body id="top">
"""

INTRO = """<header><h1>设计三组盲测 · 自动评分</h1>
<p>A 组只看公共题面。B 组另有前端实现和界面审查指南。C 组在 B 组基础上增加设计系统指南。</p>
<p>每卷 10 项可测要求，每项 1 分。分数不评价审美。截图仅供复核，交互以实测记录为准。</p>
<p>有效、无效和缺测覆盖全部计划。其余指标只比较同模型、同题、同轮的完整三卷。
无效卷计 0 分，任一卷缺测则三卷均排除。任一纳入卷用量不全时，三组该项总计均留空。— 表示数据不足或不适用。</p>
<a href="scores.csv">逐卷分数 CSV</a>　<a href="summary.json">汇总 JSON</a></header>
"""


def write_report(out: Path, rows: list[dict]) -> None:
    """Write an offline report from the full trial plan, including explicit missing rows."""
    models = _group(rows)
    stats = {model: _summarize(groups) for model, groups in models.items()}
    tables = "".join(f"<section>{_table(model, stats[model], i)}</section>" for i, model in enumerate(models))
    samples = "".join(_details(model, groups, i) for i, (model, groups) in enumerate(models.items()))
    page = HEAD + INTRO + f'<main><div class="tables">{tables}</div>{samples}</main></body></html>\n'
    summary = json.dumps({"models": stats}, ensure_ascii=False, indent=2, allow_nan=False)
    out.mkdir(exist_ok=True, parents=True)
    _write_csv(out / "scores.csv", models)
    (out / "summary.json").write_text(summary + "\n", encoding="utf-8")
    (out / "blind.html").write_text(_blind(rows), encoding="utf-8")
    (out / "report.html").write_text(page, encoding="utf-8")
