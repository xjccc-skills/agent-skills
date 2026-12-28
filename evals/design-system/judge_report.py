"""Summarize cross-model visual reviews on matched panels, independently of other scores."""
from html import escape
from statistics import fmean

from compare_report import (CASES, HEAD, RUBRIC, SET_NAMES, comparisons, pair_stats,
                            pause_notice, record, screenshots, task_sets)
from trial import ABLATIONS, ARM_GUIDES, ARMS, FROZEN_SUITES, PAPER_SUITES, SCORER
import visual_review as visual

SOURCES = {**{suite: f"{suite} 原始截图" for suite in ("D2", *PAPER_SUITES)},
           **{f"{suite}-recheck": f"{suite} 原答离线复查" for suite in FROZEN_SUITES}}

OPPOSING = {"C-B": "opposing", "A-B": "opposing_a_b", "C-A": "opposing_c_a"}
FLAGS = {"low_coverage": "共同评委不足 2 位",
         **{flag: f"{pair} · 评委偏好相反" for pair, flag in OPPOSING.items()},
         "visual_gap": "视觉至少 9 分且交互低于 6 分"}


def _stats(groups, ratings, source, totals):
    stats = visual._summary(groups, ratings)
    arms = stats["arms"]
    for arm in ("A", "C"):
        arms[arm]["delta_vs_b"] = (arms[arm]["mean_points"] - arms["B"]["mean_points"]
                                   if stats["paired"] else None)
    paired = [g for g in groups.values() if visual._paired(g, ratings)]
    stats["contrasts"] = {}
    for pair in comparisons(source):
        left, right = pair.split("-")
        stats["contrasts"][pair] = pair_stats([totals[g[left]] - totals[g[right]] for g in paired])
    return stats


def _card(title, stats):
    changes = []
    for pair, values in stats["contrasts"].items():
        change = f'{values["delta"]:+.2f}' if values["paired"] else "—"
        label = pair.replace("-", " − ")
        changes.append(f'<p>{label} <strong>{change}</strong> · 胜 / 平 / 负 {record(values)}</p>')
    return (f'<section><h3>{escape(title)}</h3><p>完整配对 {stats["paired"]} / {stats["planned"]}'
            f'</p>{"".join(changes)}{visual._table(stats)}</section>')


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


def _flag_group(review, slot, group, panel, matched, points):
    model, case, repeat = slot
    context = dict(model=model, case=case, repeat=repeat, common=len(matched))
    if len(matched) < 2:
        review["low_coverage"].append(context)
    if not matched:
        return
    totals = {arm: [sum(panel[j][key]["scores"]) for j in matched] for arm, key in group.items()}
    for pair, flag in OPPOSING.items():
        if flag in review:
            left, right = pair.split("-")
            deltas = [x - y for x, y in zip(totals[left], totals[right], strict=True)]
            if min(deltas) < 0 < max(deltas):
                review[flag].append(context)
    for arm, key in group.items():
        mean = fmean(totals[arm])
        if mean >= 9 and key in points and points[key] < 6:
            review["visual_gap"].append(dict(context, arm=arm, id=key, visual=mean, interaction=points[key]))


def _queue(review, anchors):
    html = ['<h2>建议复核</h2><p>复核提示不改变视觉分。偏好相反表示同一组对照中有共同评委偏好左侧，也有人偏好右侧。</p>']
    for key, entries in review.items():
        title = FLAGS[key]
        unit = "份" if key == "visual_gap" else "组"
        if not entries:
            html.append(f"<p>{title} · 0 {unit}</p>")
            continue
        html.append(f'<details><summary>{title} · {len(entries)} {unit}</summary><ul>')
        for item in entries:
            model, case, repeat = item["model"], item["case"], item["repeat"]
            label = f'{escape(model)} · {CASES[case]} · 第 {repeat} 轮 · {item["common"]} 位共同评委'
            if key == "visual_gap":
                label += f' · {item["arm"]} 组视觉 {item["visual"]:.2f} 分，交互 {item["interaction"]} 分'
            html.append(f'<li><a href="#{anchors[model, case, repeat]}">{label}</a></li>')
        html.append("</ul></details>")
    return "".join(html)


def build(groups: dict, results: dict, points: dict | None = None, *,
          source: str = "unknown", source_scorer=None, panel_name: str = "custom", paused=()) -> tuple[dict, str]:
    """Use one vote per author/task/round, regardless of the number of eligible judges."""
    assigned = {j: {} for j in results}
    ratings = {j: {} for j in results}
    all_groups, means, totals, details = {}, {}, {}, []
    anchors, replicated = {}, {}
    review = {"low_coverage": [], **{OPPOSING[pair]: [] for pair in comparisons(source)}, "visual_gap": []}
    for model, tasks in sorted(groups.items()):
        details.append(f"<h2>{escape(model)} · 逐题依据</h2>")
        for (case, repeat), group in sorted(tasks.items()):
            slot = (model, case, repeat)
            all_groups[slot] = group
            anchor = anchors[slot] = f"group-{len(all_groups)}"
            title = f"{CASES[case]} · 第 {repeat} 轮"
            panel = {j: rows for j, rows in sorted(results.items()) if j.casefold() != model.casefold()
                     and all(key in rows for key in group.values())}
            matched = []
            for judge, rows in panel.items():
                assigned[judge][slot] = group
                if all("scores" in rows[key] for key in group.values()):
                    matched.append(judge)
                    for key in group.values():
                        ratings[judge][key] = (rows[key]["scores"], rows[key]["note"])
            _flag_group(review, slot, group, panel, matched, points or {})
            if not panel:
                details.append(f'<p id="{anchor}">{title} · 缺少成套截图或无其他评委，整组排除</p>')
                continue
            if len(matched) >= 2:
                replicated[slot] = group
            if matched:
                for key in group.values():
                    votes = [ratings[j][key][0] for j in matched]
                    means[key] = ([fmean(column) for column in zip(*votes, strict=True)], "")
                    # Average integer totals directly so equal scores stay ties despite rounding of dimensions.
                    totals[key] = fmean(map(sum, votes))
            label = f"共同评委 {len(matched)} / {len(panel)}" if matched else "无共同评委，整组排除"
            details.append(f'<details id="{anchor}"><summary>{title} · {label}</summary><div class="samples">')
            details.extend(_sample(arm, group[arm], panel, matched, means) for arm in ARMS)
            details.append("</div></details>")

    overall = _stats(all_groups, means, source, totals)
    multi_judge = _stats(replicated, means, source, totals)
    sets = {label: _stats(group, means, source, totals) for label, group in task_sets(all_groups).items()}
    split = ""
    if len(sets) > 1:
        split = '<div class="tables">' + "".join(_card(v, sets[k]) for k, v in SET_NAMES.items()) + '</div>'
    cases = {case: _stats({k: g for k, g in all_groups.items() if k[1] == case}, means, source, totals)
             for case in sorted({k[1] for k in all_groups})}
    models = {model: _stats(tasks, means, source, totals) for model, tasks in sorted(groups.items())}
    judges = {}
    for judge in sorted(results):
        scores = {key: sum(row[0]) for key, row in ratings[judge].items()}
        judges[judge] = _stats(assigned[judge], ratings[judge], source, scores)
    edition = source.removesuffix("-recheck") if source in SOURCES else "来源未核验"
    arms = (f"<p>{escape(ARM_GUIDES[edition])}"
            "A − B 比较通用入口的增益，C − A 比较专页的额外增益。</p>" if edition in ABLATIONS else "")
    page = [HEAD, f"<main><h1>{edition} 视觉盲评 · 模型评委</h1>",
            f"<p>截图来源 · {SOURCES.get(source, '未知批次')}　交互评分器 {escape(source_scorer or '原版未标记')}　"
            f"视觉报告评分器 {SCORER}　"
            f"评委档位 · {escape(panel_name)}　共 {len(results)} 位</p>",
            pause_notice(paused), arms,
            "<p>每题仅采用评齐三卷的共同评委，排除同名自评。先对每个维度取评委均值，再对完整配对等权平均。"
            "C − B 为两组视觉均分之差。— 表示没有可比数据。</p>",
            f"<details><summary>五项视觉量表</summary><p>{escape(RUBRIC)}</p></details>",
            f'<div class="tables">{_card("全部配对", overall)}'
            f'{_card("至少两位共同评委的子集", multi_judge)}</div>',
            split, _queue(review, anchors),
            '<h2>按题查看</h2><div class="tables">']
    page.extend(_card(CASES[case], stats) for case, stats in cases.items())
    page.append('</div><h2>按生成型号</h2><div class="tables">')
    page.extend(_card(model, stats) for model, stats in models.items())
    page.append('</div><h2>按评委</h2><p>分母只含分配给该评委的组合。</p><div class="tables">')
    page.extend(_card(judge, stats) for judge, stats in judges.items())
    page.extend(["</div>", *details, "</main></body></html>\n"])
    summary = dict(overall=overall, sets=sets, multi_judge=multi_judge, models=models, cases=cases, judges=judges,
                   review=review, paused=list(paused), scorer=SCORER)
    return summary, "".join(page)
