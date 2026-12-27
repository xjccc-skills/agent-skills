"""Summarize cross-model visual reviews on matched panels, independently of other scores."""
from html import escape
from statistics import fmean

from compare_report import CASES, HEAD, RUBRIC, screenshots
from trial import ARMS
import visual_review as visual


def _stats(groups, ratings):
    stats = visual._summary(groups, ratings)
    arms = stats["arms"]
    for arm in ("A", "C"):
        arms[arm]["delta_vs_b"] = (arms[arm]["mean_points"] - arms["B"]["mean_points"]
                                   if stats["paired"] else None)
    return stats


def _card(title, stats):
    delta = stats["arms"]["C"]["delta_vs_b"]
    change = "—" if delta is None else f"{delta:+.2f}"
    return (f'<section><h3>{escape(title)}</h3><p>完整配对 {stats["paired"]} / {stats["planned"]}'
            f'　C − B <strong>{change}</strong></p>{visual._table(stats)}</section>')


def _sample(arm, key, panel, matched, means):
    if matched:
        totals = [sum(panel[j][key]["scores"]) for j in matched]
        title = f"{sum(means[key][0]):.2f} 分"
        if len(totals) > 1:
            title += f" · 最高与最低差 {max(totals) - min(totals)} 分"
    else:
        title = "未纳入"
    info = [f"<h3>{arm} 组 · {title}</h3><code>{key}</code>"]
    for judge, records in panel.items():
        row = records[key]
        if "error" in row:
            info.append(f'<p class="notes">{escape(judge)} · {escape(row["error"])}</p>')
        else:
            label = "" if judge in matched else " · 三卷未评齐，排除"
            marks = "　".join(f"{d} {n}" for d, n in zip(visual.DIMENSIONS, row["scores"], strict=True))
            info.append(f'<p><strong>{escape(judge)} · {sum(row["scores"])} 分{label}</strong>'
                        f'<br>{marks}<br>{escape(row["note"])}</p>')
    images = screenshots({"id": key, "screenshots": visual._images(key)})
    return f'<article><div>{"".join(info)}</div>{images}</article>'


def build(groups: dict, results: dict) -> tuple[dict, str]:
    """Use one vote per author/task/round, regardless of the number of eligible judges."""
    assigned = {j: {} for j in results}
    ratings = {j: {} for j in results}
    all_groups, means, details = {}, {}, []
    for model, tasks in sorted(groups.items()):
        details.append(f"<h2>{escape(model)} · 逐题依据</h2>")
        for (case, repeat), group in sorted(tasks.items()):
            slot = (model, case, repeat)
            all_groups[slot] = group
            title = f"{CASES[case]} · 第 {repeat} 轮"
            panel = {j: rows for j, rows in sorted(results.items()) if j.casefold() != model.casefold()
                     and all(key in rows for key in group.values())}
            if not panel:
                details.append(f"<p>{title} · 缺少成套截图或无其他评委，整组排除</p>")
                continue
            matched = []
            for judge, rows in panel.items():
                assigned[judge][slot] = group
                if all("scores" in rows[key] for key in group.values()):
                    matched.append(judge)
                    for key in group.values():
                        ratings[judge][key] = (rows[key]["scores"], rows[key]["note"])
            if matched:
                for key in group.values():
                    votes = [ratings[j][key][0] for j in matched]
                    means[key] = ([fmean(column) for column in zip(*votes, strict=True)], "")
            label = f"共同评委 {len(matched)} / {len(panel)}" if matched else "无共同评委，整组排除"
            details.append(f'<details><summary>{title} · {label}</summary><div class="samples">')
            details.extend(_sample(arm, group[arm], panel, matched, means) for arm in ARMS)
            details.append("</div></details>")

    overall = _stats(all_groups, means)
    models = {model: _stats(tasks, means) for model, tasks in sorted(groups.items())}
    judges = {judge: _stats(assigned[judge], ratings[judge]) for judge in sorted(results)}
    page = [HEAD, "<main><h1>D2 视觉盲评 · 模型评委</h1>",
            "<p>每题仅采用评齐三卷的共同评委，排除同名自评。先对每个维度取评委均值，再对完整配对等权平均。"
            "C − B 为两组视觉均分之差。— 表示没有可比数据。</p>",
            f"<details><summary>五项视觉量表</summary><p>{escape(RUBRIC)}</p></details>",
            f'<div class="tables">{_card("全部配对", overall)}</div>',
            "<h2>按生成型号</h2>", '<div class="tables">']
    page.extend(_card(model, stats) for model, stats in models.items())
    page.append('</div><h2>按评委</h2><p>分母只含分配给该评委的组合。</p><div class="tables">')
    page.extend(_card(judge, stats) for judge, stats in judges.items())
    page.extend(["</div>", *details, "</main></body></html>\n"])
    return {"overall": overall, "models": models, "judges": judges}, "".join(page)
