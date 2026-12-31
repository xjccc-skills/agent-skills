"""Render paired automatic scores and local screenshots without loading submissions."""
import csv
from collections import Counter
from html import escape
from itertools import groupby
import json
from operator import itemgetter
from pathlib import Path
import re
from statistics import fmean

import field_cases
from new_cases import TITLES
import visual_d7
from trial import ABLATIONS, ARM_GUIDES, ARMS, CHECK, D7, D7_SUITES, SCORER, SUITE, case_set, routed_guide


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
         "itinerary": "行程编辑", **TITLES, **field_cases.TITLES}
STATUS = {"rated": "有效", "invalid": "无效", "missing": "缺测"}
DISPATCH = {"unissued": "未签发", "pending": "已签发无回执", "error": "请求失败", "answered": "收到答卷",
            "unknown": "签发情况未知"}
VIEWPORTS = {"narrow": "窄屏", "wide": "宽屏"}


def _paths(key):
    return {size: f"shots/{key}-{size}.png" for size in VIEWPORTS}


SET_NAMES = {"original": "原五题", "new": "新增十五题", "field": "产品开发题", "holdout": "独立保留题"}


def task_sets(groups):
    """Split model/case/repeat triples without changing the denominator of either set."""
    parts = {}
    for slot, group in groups.items():
        label = case_set(slot[1])
        parts.setdefault(label, {})[slot] = group
    return parts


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


def comparisons(suite):
    return ("C-B", "A-B", "C-A") if suite.removesuffix("-recheck") in ABLATIONS else ("C-B",)


def pair_stats(deltas):
    """Summarize one difference per eligible model, case and round."""
    count = len(deltas)
    return dict(paired=count, delta=fmean(deltas) if count else None,
                wins=sum(d > 0 for d in deltas) if count else None,
                ties=deltas.count(0) if count else None,
                losses=sum(d < 0 for d in deltas) if count else None)


def _effect(samples, pair):
    """Compare complete triples. A zero score is an observation, a missing page isn't."""
    left, right = pair.split("-")
    values = [(key[1], row[left] - row[right]) for key, row in samples.items()
              if all(row[a] is not None for a in ARMS)]
    diffs = [value for _, value in values]
    tasks = sorted({case for case, _ in values})
    omissions = []
    if len(tasks) > 1:
        for case in tasks:
            omissions.append(fmean(value for task, value in values if task != case))
    bounds = [min(omissions), max(omissions)] if omissions else None
    return dict(planned=len(samples), tasks=len(tasks), leave_one_task_out=bounds, **pair_stats(diffs))


def contribution_report(suite, grouped_scores):
    """Keep independent comparisons within one experiment and set. Never pool holdouts."""
    if suite not in D7_SUITES:
        return {}, ""
    routed = {key: scores for key, scores in grouped_scores.items() if routed_guide(key[1])}
    controls = {key: scores for key, scores in grouped_scores.items() if key not in routed}
    if suite == D7:
        comparisons = [("通用入口", "A-B", grouped_scores), ("触发专项", "C-A", routed),
                       ("同提示对照", "C-A", controls)]
    elif suite == CHECK:
        comparisons = [("状态自检", "A-B", grouped_scores), ("已有状态自检，再核对首屏", "C-A", grouped_scores)]
    else:
        comparisons = [("按需选读后核对首屏", "A-B", grouped_scores),
                       ("已有首屏自检，再核对状态", "C-A", grouped_scores)]
    result = {}
    parts = ['<section><h2>单项贡献</h2><p>每个差值只比较本实验中三卷均可评的同题、同作者、同轮样本。'
             '逐题排除范围显示每次去掉一道题后均差的最小值和最大值。只有一道题时不计算。</p>']
    if suite == D7:
        parts.append('<p>未触发专项时 C 与 A 的题面相同，单列为同提示对照，用来观察重复生成的波动。</p>')
    for label, pair, subset in comparisons:
        for name, sample in task_sets(subset).items():
            stats = _effect(sample, pair)
            result.setdefault(label, {})[name] = dict(pair=pair, **stats)
            bounds = stats["leave_one_task_out"]
            diff = _number(stats["delta"], "+.3f")
            span = f'{bounds[0]:+.3f} 至 {bounds[1]:+.3f}' if bounds else "—"
            parts.append(f'<p>{SET_NAMES[name]} · {label}（{pair}） <strong>{diff}</strong> · '
                         f'可比 {stats["paired"]}/{stats["planned"]} · 胜 / 平 / 负 {record(stats)} · '
                         f'逐题排除 {span}</p>')
    parts.append('</section>')
    return result, "".join(parts)


def _page_quality(groups, left, right):
    # Invalid answers have a delivery score of zero but no observable page.
    return pair_stats([g[left]["points"] - g[right]["points"] for g in groups.values()
                       if g[left]["status"] == g[right]["status"] == "rated"])


def _dispatch(row):
    # A missing historical record need not mean that the request was sent.
    state = row.get("dispatch", "unknown" if row["status"] == "missing" else "answered")
    if state not in DISPATCH:
        raise ValueError("无法识别签发状态")
    return state


def _delivery(rows):
    dispatch = Counter(_dispatch(r) for r in rows)
    rated = [r["points"] for r in rows if r["status"] == "rated"]
    issued = [r for r in rows if _dispatch(r) in ("pending", "error", "answered")]
    timed_errors = [r["seconds"] for r in issued if _dispatch(r) == "error" and r["seconds"] is not None]
    cost = dict(issued=len(issued), timed_errors=len(timed_errors),
                error_seconds=sum(timed_errors) if timed_errors else None)
    # A failed, invalid or interrupted request may still consume time and tokens.
    for field in ("input_tokens", "output_tokens", "tokens", "seconds"):
        values = [r[field] for r in issued if r.get(field) is not None]
        complete = bool(issued) and len(values) == len(issued) and not dispatch["unknown"]
        total = sum(values) if values else None
        cost[field] = dict(known=len(values), known_total=total, complete=complete,
                           per_rated=total / len(rated) if complete and rated else None)
    return dict(dispatch={key: dispatch[key] for key in DISPATCH}, cost=cost,
                delivery_rate=len(rated) / len(rows) if rows else None,
                rated_mean=fmean(rated) if rated else None)


def _contrast(groups, left, right):
    """Keep the primary complete-triple estimate and show sensitivity to missing arms."""
    complete, available = [], []
    lower = upper = 0
    for group in groups.values():
        x, y = group[left]["points"], group[right]["points"]
        if x is not None and y is not None:
            available.append(x - y)
            if _paired(group):
                complete.append(x - y)
        lower += (0 if x is None else x) - (10 if y is None else y)
        upper += (10 if x is None else x) - (0 if y is None else y)
    return {
        "complete_delta": sum(complete) / len(complete) if complete else None,
        "available": len(available),
        "excluded_by_third": len(available) - len(complete),
        "available_delta": sum(available) / len(available) if available else None,
        "planned_bounds": [lower / len(groups), upper / len(groups)] if groups else None,
    }


def _summarize(groups, suite=SUITE):
    paired = [group for group in groups.values() if _paired(group)]
    # A usage metric is comparable only if all three arms have it for every included task.
    complete = {
        field: bool(paired) and all(row[field] is not None for group in paired for row in group.values())
        for field in ("tokens", "seconds")
    }
    arms = {}
    for arm in ARMS:
        rows = [group[arm] for group in groups.values()]
        statuses = [row["status"] for row in rows]
        points = sum(group[arm]["points"] for group in paired) if paired else None
        diffs = [group[arm]["points"] - group["B"]["points"] for group in paired if arm != "B"]
        arms[arm] = {
            **_delivery(rows),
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
    contrasts = {pair: _contrast(groups, *pair.split("-")) for pair in comparisons(suite)}
    quality = {pair: _page_quality(groups, *pair.split("-")) for pair in comparisons(suite)}
    return dict(planned=len(groups), paired=len(paired), arms=arms, contrasts=contrasts, page_quality=quality)


def _csv_value(value):
    if isinstance(value, str) and re.match(r"[\s\ufeff\x00]*[=+@＝＋－＠-]", value):
        return "'" + value
    return value


def _write_csv(path, models):
    fields = ("id", "model", "case", "repeat", "arm", "status", "points", "tokens", "seconds", "reason")
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([*fields, "paired", "checks", *VIEWPORTS, "diagnostics", "dispatch",
                         "input_tokens", "output_tokens"])
        for groups in models.values():
            for group in groups.values():
                for row in group.values():
                    shots = _paths(row["id"]).values()
                    writer.writerow([
                        *(_csv_value(row[name]) for name in fields),
                        _paired(group), json.dumps(row["checks"], ensure_ascii=False),
                        *(shot if shot in row["screenshots"] else "" for shot in shots),
                        json.dumps(row.get("diagnostics", []), ensure_ascii=False), _dispatch(row),
                        row.get("input_tokens"), row.get("output_tokens"),
                    ])


def _number(value, spec="d"):
    return "—" if value is None else format(value, spec)


def record(stats):
    if stats["wins"] is None:
        return "—"
    return f'{stats["wins"]} / {stats["ties"]} / {stats["losses"]}'


def pause_notice(reasons):
    if not reasons:
        return ""
    items = "".join(f"<li>{escape(reason)}</li>" for reason in reasons)
    return f'<aside class="notes"><strong>已暂停派发，以下为阶段结果</strong><ul>{items}</ul></aside>'


def _metrics(arms, title, metrics):
    headers = "".join(f'<th scope="col">{arm} 组</th>' for arm in ARMS)
    table = [f'<table><thead><tr><th scope="col">{title}</th>{headers}</tr></thead><tbody>']
    for label, metric in metrics.items():
        cells = "".join(f"<td>{metric(arms[arm])}</td>" for arm in ARMS)
        table.append(f'<tr><th scope="row">{label}</th>{cells}</tr>')
    return "".join(table) + "</tbody></table>"


def _cost_table(arms):
    metrics = {label: (lambda a, key=key: a["dispatch"][key]) for key, label in DISPATCH.items()
               if key != "unknown" or any(arm["dispatch"][key] for arm in arms.values())}
    metrics.update({
        "已签发": lambda a: a["cost"]["issued"],
        "失败计时份数": lambda a: a["cost"]["timed_errors"],
        "已知失败秒数": lambda a: _number(a["cost"]["error_seconds"], ",.2f"),
    })
    for field, label, spec in (("input_tokens", "输入 Token", ","), ("output_tokens", "输出 Token", ","),
                               ("tokens", "Token", ","), ("seconds", "秒数", ",.2f")):
        metrics[f"{label}已知份数"] = lambda a, k=field: a["cost"][k]["known"]
        metrics[f"已知{label}合计"] = lambda a, k=field, s=spec: _number(a["cost"][k]["known_total"], s)
        metrics[f"每份可评{label}"] = lambda a, k=field: _number(a["cost"][k]["per_rated"], ",.2f")
    return _metrics(arms, "派发与成本", metrics)


def _table(model, stats, index=None):
    planned, paired, arms = stats["planned"], stats["paired"], stats["arms"]
    link = "" if index is None else f'　<a href="#samples-{index}">逐题查看 ↓</a>'
    table = [f'<h2>{escape(model)}</h2><p>交付完整配对 {paired} / {planned}{link}</p>']
    table.append(_metrics(arms, "全部计划", {
        "可评 / 计划": lambda a: f'{a["rated"]} / {planned}',
        "交付成功率": lambda a: _number(a["delivery_rate"], ".1%"),
        "无效": lambda a: a["invalid"],
        "缺测": lambda a: a["missing"],
        "可评页均分": lambda a: _number(a["rated_mean"], ".2f"),
    }))
    table.append('<h3 class="sub">页面交互 · 仅比较双方可评的同一题轮</h3>')
    for pair, values in stats["page_quality"].items():
        if not values["paired"]:
            table.append(f'<p class="notes">{pair}　双方可评 0 组，无法估计</p>')
        else:
            table.append(f'<p><strong>{pair}</strong>　双方可评 {values["paired"]} 组'
                         f' · 均差 {values["delta"]:+.2f} · 胜 / 平 / 负 {record(values)}</p>')
    table.append('<details><summary>派发与每份可评页面成本</summary>' + _cost_table(arms) + '</details>')
    table.append('<details><summary>交付分 · 无效卷计零</summary>')
    table.append(_metrics(arms, "完整三卷", {
        "总分": lambda a: _number(a["points"]),
        "均分 / 10": lambda a: _number(a["mean_points"], ".2f"),
        "满分卷": lambda a: _number(a["perfect"]),
        "低于 6 分": lambda a: _number(a["below_six"]),
        "均分差（对 B）": lambda a: _number(a["delta_vs_b"], "+.2f"),
        "胜 / 平 / 负（对 B）": record,
        "总耗时（秒）": lambda a: _number(a["seconds"], ",.2f"),
        "总 tokens": lambda a: _number(a["tokens"], ","),
    }))
    for pair, values in stats["contrasts"].items():
        delta = _number(values["complete_delta"], "+.2f")
        available = _number(values["available_delta"], "+.2f")
        limits = values["planned_bounds"]
        bounds = f"[{limits[0]:+.2f}, {limits[1]:+.2f}]" if limits else "—"
        table.append(f'<p><strong>{pair}</strong>　完整三卷 {delta}（{paired} 组）'
                     f' · 可用两卷 {available}（{values["available"]} 组） · 全计划范围 {bounds}</p>')
    return "".join(table) + "</details>"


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


def blind_page(rows, suite=SUITE):
    rubric = visual_d7.RUBRIC if suite.removesuffix("-recheck") in D7_SUITES else RUBRIC
    page = [HEAD, "<main><h1>匿名截图</h1>", f"<p>{escape(rubric + SHEET_INSTRUCTIONS)}</p>"]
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
        f'<p>{DISPATCH[_dispatch(row)]} · {_number(row["seconds"], ".2f")} 秒　{_number(row["tokens"], ",")} tokens</p>',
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
        outcome = "交付已配对" if _paired(group) else "缺测，未纳入完整三卷"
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
section details>p{padding:0 .6rem}.sub{margin-top:1rem;font-size:1rem}
code,article span{color:#55605e}ul{margin:0;padding-left:1.3rem}
@media(max-width:46rem){
body{padding:1rem}h1{font-size:1.6rem}.samples{grid-template-columns:1fr}summary span{float:none;display:block}
table{font-size:.875rem}section,.samples,summary,article{padding:.65rem}th,td{padding:.4rem .12rem}
}
</style></head><body id="top">
"""

INTRO = """<header><h1>{title}</h1>
<p>评分器 {scorer} · {arms}</p>
<p>每卷 10 项可测要求，每项 1 分。视觉评分单独汇总。复核线索帮助定位首个失败步骤，后续失分可能来自同一处问题。</p>
<p>交付成功率按可评份数除以计划份数计算。页面均分仅含可评页，组间均差按同模型、同题、同轮双方可评的页面计算，保留真实零分。</p>
<details><summary>交付分与成本怎么算</summary>
<p>交付分将无效卷记为 0 分。完整三卷排除任一缺测的组合，任一纳入卷用量不全则三组该项合计均留空。
可用两卷只要求两组都有分。全计划范围把缺测分分别按最不利和最有利的 0 或 10 分计算，不代表置信区间。</p>
<p>单页成本为本组所有已签发请求的用量之和除以可评份数，包含无效和失败请求。已知份数不足、签发情况未知或无可评页时不估算。
请求秒数为逐卷耗时之和，并行运行时可能超过实际等待时间。— 表示数据不足或不适用。</p></details>
<a href="scores.csv">逐卷分数 CSV</a>　<a href="summary.json">汇总 JSON</a></header>
"""


def _replay_table(changes):
    if not changes:
        return ""
    title = f'原答复算 · {escape(changes["source_scorer"])} → {SCORER}'
    table = _metrics(changes["arms"], "同卷前后", {
        "升分": itemgetter("improved"), "持平": itemgetter("unchanged"),
        "降分": itemgetter("decreased"), "不可比": itemgetter("unavailable"),
        "可比卷总分变化": lambda a: _number(a["delta"], "+d")
                        if a["improved"] + a["decreased"] + a["unchanged"] else "—",
    })
    return (f"<section><h2>{title}</h2>{table}"
            "<p>仅比较两次均可评的同一份原答。变化来自复算，未生成新答卷。逐卷明细见本地 changes.csv。</p></section>")


def write_report(out: Path, rows: list[dict], *, paper_suite: str = SUITE, recheck=False,
                 paused=(), changes=None) -> None:
    """Write an offline report from the full trial plan, including explicit missing rows."""
    models = _group(rows)
    suite = SUITE if paper_suite == "D2" else paper_suite
    stats = {model: _summarize(groups, suite) for model, groups in models.items()}
    tables = "".join(f"<section>{_table(model, stats[model], i)}</section>" for i, model in enumerate(models))
    samples = "".join(_details(model, groups, i) for i, (model, groups) in enumerate(models.items()))
    combined = {(model, case, repeat): group for model, groups in models.items()
                for (case, repeat), group in groups.items()}
    overall = _summarize(combined, suite)
    contribution, contribution_html = contribution_report(suite, {
        key: {arm: row["points"] if row["status"] == "rated" else None for arm, row in group.items()}
        for key, group in combined.items()
    })
    sets = {label: _summarize(group, suite) for label, group in task_sets(combined).items()}
    split = ""
    if len(sets) > 1:
        split = "".join(f"<section>{_table(title, sets[key])}</section>" for key, title in SET_NAMES.items() if key in sets)
    by_case = {case: _summarize({k: g for k, g in combined.items() if k[1] == case}, suite)
               for case in sorted({k[1] for k in combined})}
    case_tables = "".join(f"<section>{_table(CASES[k], v)}</section>" for k, v in by_case.items())
    title = (f"{escape(paper_suite)} 原答 · 离线复查交互" if recheck else f"{suite} 设计盲测 · 自动评分")
    page = (HEAD + INTRO.format(title=title, arms=ARM_GUIDES[suite], scorer=SCORER) + pause_notice(paused)
            + '<main>' + _replay_table(changes) + '<div class="tables"><section>' + _table("全部配对", overall)
            + '</section>' + split + '</div>' + contribution_html + '<details><summary>按题汇总</summary>'
            + f'<div class="tables">{case_tables}</div></details><h2>按模型查看</h2>'
            + f'<div class="tables">{tables}</div>{samples}</main></body></html>\n')
    summary = json.dumps({"suite": suite, "paper_suite": paper_suite, "recheck": recheck,
                          "scorer": SCORER, "paused": list(paused), **({"changes": changes} if changes else {}),
                          **({"contribution": contribution} if contribution else {}),
                          "overall": overall, "sets": sets, "cases": by_case, "models": stats},
                         ensure_ascii=False, indent=2, allow_nan=False)
    out.mkdir(exist_ok=True, parents=True)
    _write_csv(out / "scores.csv", models)
    (out / "summary.json").write_text(summary + "\n", encoding="utf-8")
    (out / "blind.html").write_text(blind_page(rows, suite), encoding="utf-8")
    (out / "report.html").write_text(page, encoding="utf-8")
