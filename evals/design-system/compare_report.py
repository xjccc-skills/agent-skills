"""Render paired automatic scores and local screenshots without loading submissions."""
import csv
from html import escape
from itertools import groupby
import json
from operator import itemgetter
from pathlib import Path
import re

from trial import ARMS, SUITE


RUBRIC = (
    "对照同一编号的两张原图，按层次（主次与操作入口）、排版（文字可读与对齐）、"
    "留白（间距与分组）、配色（辨识与协调）、一致性（两种宽度下的视觉语言）分别评分。"
    "每项 0 分表示有明显问题，1 分表示基本可用但有不足，2 分表示两种宽度均表现良好。"
    "只评截图中看得见的效果，不推断交互。"
)
SHEET_INSTRUCTIONS = (
    "保留编号、题目和图版。在 visual.csv 填五个整数，并在依据栏写下具体可见的细节。未评请将这六栏全部留空。"
)


CASES = {"album": "相册选页", "inbox": "旅行收件箱", "tasks": "待办浮窗", "stock": "仓库盘点",
         "itinerary": "行程编辑"}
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
            "perfect": sum(group[arm]["points"] == 10 for group in paired) if paired else None,
            "below_six": sum(group[arm]["points"] < 6 for group in paired) if paired else None,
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
        writer.writerow([*fields, "paired", "checks", *VIEWPORTS, "diagnostics"])
        for groups in models.values():
            for group in groups.values():
                for row in group.values():
                    shots = _paths(row["id"]).values()
                    writer.writerow([
                        *(_csv_value(row[name]) for name in fields),
                        _paired(group), json.dumps(row["checks"], ensure_ascii=False),
                        *(shot if shot in row["screenshots"] else "" for shot in shots),
                        json.dumps(row.get("diagnostics", []), ensure_ascii=False),
                    ])


def _number(value, spec="d"):
    return "—" if value is None else format(value, spec)


def _table(model, stats, index=None):
    def record(arm):
        if arm["wins"] is None:
            return "—"
        return f'{arm["wins"]} / {arm["ties"]} / {arm["losses"]}'

    planned, paired = stats["planned"], stats["paired"]
    headers = "".join(f'<th scope="col">{arm} 组</th>' for arm in ARMS)
    link = "" if index is None else f'　<a href="#samples-{index}">逐题查看 ↓</a>'
    table = [
        f'<h2>{escape(model)}</h2><p>完整配对 {paired} / {planned}{link}</p>',
        f'<table><thead><tr><th scope="col">指标</th>{headers}</tr></thead><tbody>',
    ]
    metrics = {
        "有效 / 计划": lambda a: f'{a["rated"]} / {planned}',
        "无效": lambda a: a["invalid"],
        "缺测": lambda a: a["missing"],
        "总分": lambda a: _number(a["points"]),
        "均分 / 10": lambda a: _number(a["mean_points"], ".2f"),
        "满分卷": lambda a: _number(a["perfect"]),
        "低于 6 分": lambda a: _number(a["below_six"]),
        "均分差（对 B）": lambda a: _number(a["delta_vs_b"], "+.2f"),
        "胜 / 平 / 负（对 B）": record,
        "总耗时（秒）": lambda a: _number(a["seconds"], ",.2f"),
        "总 tokens": lambda a: _number(a["tokens"], ","),
    }
    for label, metric in metrics.items():
        cells = "".join(f"<td>{metric(stats['arms'][arm])}</td>" for arm in ARMS)
        table.append(f'<tr><th scope="row">{label}</th>{cells}</tr>')
    return "".join(table) + "</tbody></table>"


def screenshots(row):
    figures = []
    for size, path in _paths(row["id"]).items():
        label = VIEWPORTS[size]
        if path in row["screenshots"]:
            figures.append(f'<a href="{path}">{label}原图'
                           f'<img loading="lazy" src="{path}" alt="{row["id"]} {label}截图"></a>')
        else:
            figures.append(f"<span>无{label}截图</span>")
    return "".join(figures)


def blind_page(rows):
    page = [HEAD, "<main><h1>匿名截图</h1>", f"<p>{escape(RUBRIC + SHEET_INSTRUCTIONS)}</p>"]
    by_id = sorted(rows, key=itemgetter("case", "id"))
    for case, items in groupby(by_id, key=itemgetter("case")):
        page.append(f'<h2>{CASES[case]}</h2><div class="samples">')
        for row in items:
            page.append(f'<article><code>{row["id"]}</code>{screenshots(row)}</article>')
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
    if row.get("diagnostics"):
        notes = "。".join(escape(note) for note in row["diagnostics"])
        info.append(f'<p class="notes">复核线索　{notes}</p>')
    failed = [escape(name) for name, passed in row["checks"].items() if not passed]
    if failed:
        info.append("<strong>未通过</strong><ul>" + "".join(f"<li>{name}</li>" for name in failed) + "</ul>")
    return f'<article><div>{"".join(info)}</div>{screenshots(row)}</article>'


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
.notes{padding:.6rem;background:#fff3dd;color:#744306;border-radius:.4rem}
code,article span{color:#55605e}ul{margin:0;padding-left:1.3rem}
@media(max-width:46rem){
body{padding:1rem}h1{font-size:1.6rem}.samples{grid-template-columns:1fr}summary span{float:none;display:block}
table{font-size:.875rem}section,.samples,summary,article{padding:.65rem}th,td{padding:.4rem .12rem}
}
</style></head><body id="top">
"""

INTRO = """<header><h1>{title}</h1>
<p>A 组只看公共题面。B 组另有前端实现和界面审查指南。C 组在 B 组基础上增加设计系统指南。</p>
<p>每卷 10 项可测要求，每项 1 分。视觉评分单独汇总。复核线索帮助定位首个失败步骤，后续失分可能来自同一处问题。</p>
<p>有效、无效和缺测覆盖全部计划。其余指标只比较同模型、同题、同轮的完整三卷。
无效卷计 0 分，任一卷缺测则三卷均排除。任一纳入卷用量不全时，三组该项总计均留空。— 表示数据不足或不适用。</p>
<a href="scores.csv">逐卷分数 CSV</a>　<a href="summary.json">汇总 JSON</a></header>
"""


def write_report(out: Path, rows: list[dict], *, paper_suite: str = SUITE) -> None:
    """Write an offline report from the full trial plan, including explicit missing rows."""
    models = _group(rows)
    stats = {model: _summarize(groups) for model, groups in models.items()}
    tables = "".join(f"<section>{_table(model, stats[model], i)}</section>" for i, model in enumerate(models))
    samples = "".join(_details(model, groups, i) for i, (model, groups) in enumerate(models.items()))
    combined = {(model, case, repeat): group for model, groups in models.items()
                for (case, repeat), group in groups.items()}
    overall = _summarize(combined)
    by_case = {case: _summarize({k: g for k, g in combined.items() if k[1] == case})
               for case in sorted({k[1] for k in combined})}
    case_tables = "".join(f"<section>{_table(CASES[k], v)}</section>" for k, v in by_case.items())
    title = (f"{SUITE} 设计盲测 · 自动评分" if paper_suite == SUITE else
             f"{escape(paper_suite)} 原答 · 按 {SUITE} 规则复查交互")
    page = (HEAD + INTRO.format(title=title) + '<main><div class="tables"><section>' + _table("全部配对", overall)
            + '</section></div><details><summary>按题汇总</summary>'
            + f'<div class="tables">{case_tables}</div></details><h2>按模型查看</h2>'
            + f'<div class="tables">{tables}</div>{samples}</main></body></html>\n')
    summary = json.dumps({"suite": SUITE, "paper_suite": paper_suite,
                          "overall": overall, "cases": by_case, "models": stats},
                         ensure_ascii=False, indent=2, allow_nan=False)
    out.mkdir(exist_ok=True, parents=True)
    _write_csv(out / "scores.csv", models)
    (out / "summary.json").write_text(summary + "\n", encoding="utf-8")
    (out / "blind.html").write_text(blind_page(rows), encoding="utf-8")
    (out / "report.html").write_text(page, encoding="utf-8")
