"""Summarize cross-model visual reviews on matched panels, independently of other scores."""
from html import escape
from statistics import fmean

from compare_report import (CASES, HEAD, RUBRIC, SET_NAMES, comparisons, contribution_report, pair_stats,
                            pause_notice, record, screenshots, task_sets)
from trial import ABLATIONS, ARM_GUIDES, ARMS, FROZEN_SUITES, PAPER_SUITES, SCORER
import visual_review as visual
import visual_d7

SOURCES = {**{suite: f"{suite} 原始截图" for suite in ("D2", *PAPER_SUITES)},
           **{f"{suite}-recheck": f"{suite} 原答离线复查" for suite in FROZEN_SUITES}}

OPPOSING = {"C-B": "opposing", "A-B": "opposing_a_b", "C-A": "opposing_c_a"}
FLAGS = {"low_coverage": "共同评委不足 2 位",
         "contradiction": "矛盾说明待核",
         **{flag: f"{pair} · 评委偏好相反" for pair, flag in OPPOSING.items()},
         "visual_gap": "视觉至少 9 分且交互低于 6 分",
         "interaction_gap": "交互至少 9 分且视觉低于 6 分",
         "judge_spread": "单页共同评委最高与最低分相差至少 2 分",
         "reversal": "同题视觉与交互增减方向相反"}


def _stats(groups, ratings, source, totals, dimensions):
    stats = visual._summary(groups, ratings, dimensions=dimensions)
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


def _sample(arm, key, panel, matched, means, points, dimensions):
    if matched:
        totals = [sum(panel[j][key]["scores"]) for j in matched]
        title = f"{sum(means[key][0]):.2f} 分"
        if len(totals) > 1:
            title += f" · 最高与最低差 {max(totals) - min(totals)} 分"
    else:
        title = "未纳入"
    interaction = f"{points} 分" if points is not None else "—"
    info = [f"<h3>{arm} 组 · 视觉 {title} · 交互 {interaction}</h3><code>{key}</code>"]
    for judge, records in panel.items():
        row = records[key]
        if "error" in row:
            info.append(f'<p class="notes">{escape(judge)} · {escape(row["error"])}</p>')
        else:
            label = "" if judge in matched else " · 三卷未评齐，排除"
            marks = "　".join(f"{d} {n}" for d, n in zip(dimensions, row["scores"], strict=True))
            info.append(f'<p><strong>{escape(judge)} · {sum(row["scores"])} 分{label}</strong>'
                        f'<br>{marks}<br>{escape(row["note"])}</p>')
            if row.get("contradiction"):
                info.append(f'<p class="notes">待核原文 · {escape(row["contradiction"])}</p>')
    images = screenshots({"id": key, "screenshots": visual._images(key)})
    return f'<article id="paper-{key}"><div>{"".join(info)}</div>{images}</article>'


def _flag_group(review, slot, group, panel, matched, points):
    model, case, repeat = slot
    context = dict(model=model, case=case, repeat=repeat, common=len(matched))
    if len(matched) < 2:
        review["low_coverage"].append(context)
    if not matched:
        return
    totals = {arm: [sum(panel[j][key]["scores"]) for j in matched] for arm, key in group.items()}
    for pair, flag in OPPOSING.items():
        if flag not in review:
            continue
        left, right = pair.split("-")
        deltas = [x - y for x, y in zip(totals[left], totals[right], strict=True)]
        if min(deltas) < 0 < max(deltas):
            review[flag].append(context)
        a, b = group[left], group[right]
        if a in points and b in points:
            change = points[a] - points[b]
            if change * sum(deltas) < 0:
                review["reversal"].append(dict(context, pair=pair, left_id=a, right_id=b,
                                               visual_delta=fmean(deltas), interaction_delta=change))
    for arm, key in group.items():
        scores = totals[arm]
        mean = fmean(scores)
        page = dict(context, arm=arm, id=key, visual=mean, interaction=points.get(key))
        if "contradiction" in review:
            notes = {j: panel[j][key]["contradiction"] for j in matched if panel[j][key]["contradiction"]}
            if notes:
                review["contradiction"].append(dict(page, dimension=visual_d7.DIMENSIONS[0], evidence=notes))
        if max(scores) - min(scores) >= 2:
            review["judge_spread"].append(dict(page, highest=max(scores), lowest=min(scores)))
        if key in points:
            if mean >= 9 and points[key] < 6:
                review["visual_gap"].append(page)
            elif points[key] >= 9 and mean < 6:
                review["interaction_gap"].append(page)


def _queue(review, anchors):
    html = ['<h2>建议复核</h2><p>提示不改分，一页可命中多项。仅用评齐三卷的共同评委。'
            '偏好相反表示有评委偏好左侧，也有人偏好右侧。方向相反指同一对照的视觉均差与交互分差一正一负，平局不计。</p>']
    if "contradiction" in review:
        html.append(f"<p>{visual_d7.REVIEW_NOTE}</p>")
    for key, entries in review.items():
        title = FLAGS[key]
        unit = "份" if key in ("visual_gap", "interaction_gap", "judge_spread", "contradiction") else "组"
        if key == "reversal":
            unit = "对"
        if not entries:
            html.append(f"<p>{title} · 0 {unit}</p>")
            continue
        html.append(f'<details><summary>{title} · {len(entries)} {unit}</summary><ul>')
        for item in entries:
            model, case, repeat = item["model"], item["case"], item["repeat"]
            label = f'{escape(model)} · {CASES[case]} · 第 {repeat} 轮 · {item["common"]} 位共同评委'
            anchor = anchors[model, case, repeat]
            if "id" in item:
                anchor = f'paper-{item["id"]}'
            if key in ("visual_gap", "interaction_gap"):
                label += f' · {item["arm"]} 组视觉 {item["visual"]:.2f} 分，交互 {item["interaction"]} 分'
            elif key == "judge_spread":
                label += f' · {item["arm"]} 组最高 {item["highest"]} 分，最低 {item["lowest"]} 分'
            elif key == "contradiction":
                label += f' · {item["arm"]} 组 · {item["dimension"]} · {len(item["evidence"])} 票待核'
            elif key == "reversal":
                label += f' · {item["pair"]} 视觉 {item["visual_delta"]:+.2f} 分，交互 {item["interaction_delta"]:+d} 分'
            html.append(f'<li><a href="#{anchor}">{label}</a></li>')
        html.append("</ul></details>")
    return "".join(html)


def build(groups: dict, results: dict, points: dict | None = None, *,
          source: str = "unknown", source_scorer=None, panel_name: str = "custom",
          paused=(), reviewed_with: str | None = None, rubric_name=None, cost=None) -> tuple[dict, str]:
    """Use one vote per author/task/round, regardless of the number of eligible judges."""
    points = points or {}
    rubric_name = visual_d7.select(source, rubric_name)
    extended = rubric_name == "extended"
    dimensions = visual_d7.DIMENSIONS if extended else visual.DIMENSIONS
    rubric = visual_d7.RUBRIC if extended else RUBRIC
    assigned = {j: {} for j in results}
    ratings = {j: {} for j in results}
    all_groups, means, totals, details = {}, {}, {}, []
    anchors, replicated = {}, {}
    review = {flag: [] for flag in FLAGS if flag not in OPPOSING.values()}
    if not extended:
        del review["contradiction"]
    review.update({OPPOSING[pair]: [] for pair in comparisons(source)})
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
            _flag_group(review, slot, group, panel, matched, points)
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
            details.extend(_sample(arm, group[arm], panel, matched, means, points.get(group[arm]), dimensions)
                           for arm in ARMS)
            details.append("</div></details>")

    def stats_for(subset):
        return _stats(subset, means, source, totals, dimensions)

    overall = stats_for(all_groups)
    multi_judge = stats_for(replicated)
    contribution, contribution_html = contribution_report(source, {
        slot: {arm: totals.get(key) for arm, key in group.items()}
        for slot, group in all_groups.items()})
    sets = {label: stats_for(group) for label, group in task_sets(all_groups).items()}
    split = ""
    if len(sets) > 1:
        cards = [_card(v, sets[k]) for k, v in SET_NAMES.items() if k in sets]
        split = '<div class="tables">' + "".join(cards) + '</div>'
    cases = {case: stats_for({k: g for k, g in all_groups.items() if k[1] == case})
             for case in sorted({k[1] for k in all_groups})}
    models = {model: stats_for(tasks) for model, tasks in sorted(groups.items())}
    judges = {}
    for judge in sorted(results):
        scores = {key: sum(row[0]) for key, row in ratings[judge].items()}
        judges[judge] = _stats(assigned[judge], ratings[judge], source, scores, dimensions)
    edition = source.removesuffix("-recheck") if source in SOURCES else "来源未核验"
    arms = f"<p>{escape(ARM_GUIDES[edition])}</p>" if edition in ABLATIONS else ""
    page = [HEAD, f"<main><h1>{edition} 视觉盲评 · 模型评委</h1>",
            f"<p>截图来源 · {SOURCES.get(source, '未知批次')}　交互评分器 {escape(source_scorer or '原版未标记')}　"
            f"视觉报告评分器 {SCORER}　"
            f"评委档位 · {escape(panel_name)}　共 {len(results)} 位</p>",
            f"<p>离线复核 · 沿用 {escape(reviewed_with)} 评审回执，未补发请求。</p>" if reviewed_with else "",
            pause_notice(paused), arms,
            "<p>每题仅采用评齐三卷的共同评委，排除同名自评。先对每个维度取评委均值，再对完整配对等权平均。"
            "C − B 为两组视觉均分之差。— 表示没有可比数据。</p>",
            f"<p>{visual_d7.LABELS[rubric_name]} · 只观察两幅初始截图，操作结果未知。</p>",
            f"<p>{visual_d7.cost_text(cost)}{visual_d7.COST_NOTE}</p>" if cost else "",
            f'<details><summary>五项视觉量表</summary><p style="padding:0 1rem .5rem">{escape(rubric)}</p></details>',
            f'<div class="tables">{_card("全部配对", overall)}'
            f'{_card("至少两位共同评委的子集", multi_judge)}</div>',
            split, contribution_html, _queue(review, anchors),
            '<h2>按题查看</h2><div class="tables">']
    page.extend(_card(CASES[case], stats) for case, stats in cases.items())
    page.append('</div><h2>按生成型号</h2><div class="tables">')
    page.extend(_card(model, stats) for model, stats in models.items())
    page.append('</div><h2>按评委</h2><p>分母只含分配给该评委的组合。</p><div class="tables">')
    page.extend(_card(judge, stats) for judge, stats in judges.items())
    page.extend(["</div>", *details, "</main></body></html>\n"])
    summary = dict(overall=overall, sets=sets, multi_judge=multi_judge, models=models, cases=cases, judges=judges,
                   review=review, paused=list(paused), scorer=SCORER, cost=cost,
                   rubric_name=rubric_name, dimensions=list(dimensions))
    if contribution:
        summary["contribution"] = contribution
    return summary, "".join(page)
