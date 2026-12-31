"""Preserve planned denominators. Compare page decisions only on jointly valid selections."""
from collections import Counter, defaultdict

import bootstrap23
from evaluate import metrics as base_metrics
from scoring import measured_sum, paired, ratio, write_csv
from judge import PARTS
from digest22 import LABELS, fraction


def triple(row):
    return row["model"], row["task"], row["repeat"]


def matched_rows(rows):
    excluded = {triple(r) for r in rows if r["status"] in ("missing", "error")}
    return [r for r in rows if triple(r) not in excluded]


def page_stats(rows, arms):
    groups = defaultdict(dict)
    for r in rows:
        if r["arm"] in arms:
            groups[triple(r)][r["arm"]] = r
    common = [g for g in groups.values() if all(g[a]["select_status"] == "ok" for a in arms)]
    for arm in arms:
        planned = [r for r in rows if r["arm"] == arm]
        valid = [r for r in planned if r["select_status"] == "ok"]
        for scope, subset in (("valid", valid), ("common", [g[arm] for g in common])):
            totals = {k: sum(r[k] for r in subset) for k in (
                "select_exact", "all_pages", "selected", "hit_pages", "omitted_pages", "extra_pages")}
            hits = totals["hit_pages"]
            yield dict(scope=scope, arm=arm, planned=len(planned), valid=len(valid), n=len(subset), **totals,
                       precision=ratio(hits, totals["selected"]), recall=ratio(hits, hits + totals["omitted_pages"]),
                       select_tokens=measured_sum(r["select_tokens"] for r in subset))


def development_stats(rows, prefix):
    valid = [r for r in rows if r[prefix + "status"] == "ok"]
    evidence = [r[prefix + "evidence"] for r in valid if r[prefix + "evidence"] is not None]
    hidden = sum(r[prefix + "public_only"] for r in valid)
    claims = [r for r in rows if r[prefix + "ready"] is True]
    wrong = sum(r[prefix + "false_ready"] for r in claims)
    return dict(dev_ok=len(valid), dev_unscored=len(rows) - len(valid),
                public_only=hidden, public_only_rate=ratio(hidden, len(valid)),
                missed=measured_sum(r[prefix + "missed"] for r in valid),
                declared=len(claims), false_ready=wrong, false_ready_rate=ratio(wrong, len(claims)),
                false_ready_unscored=sum(r[prefix + "status"] != "ok" for r in claims),
                evidence=sum(evidence), evidence_n=len(evidence), evidence_rate=ratio(sum(evidence), len(evidence)))


def metrics(rows, retry_enabled):
    result = base_metrics(rows)
    for phase in ("select", "first", "retry"):
        active = [r for r in rows if r[phase + "_sent"]]
        result[phase + "_sent"] = len(active)
        result[phase + "_tokens"] = measured_sum(r[phase + "_tokens"] for r in active)
    development = [r for r in rows if r["first_sent"]]
    first_ns = measured_sum(r["first_ns"] for r in development)
    result["first_seconds"] = first_ns / 1e9 if first_ns is not None else None
    for prefix in ("first_", ""):
        stats = development_stats(development, prefix)
        result.update({prefix + k: v for k, v in stats.items()})
    for key in ("no_retry_failed", "retry_unresolved"):
        result[key] = sum(r[key] for r in development)
    result["retry_unscored"] = sum(r["retry"] and r["status"] != "ok" for r in development)
    result["dev_retry_rate"] = ratio(result["retry"], result["first_sent"])
    if not retry_enabled:
        result["retry_rate"] = result["dev_retry_rate"] = None
    result["reconnects"] = sum(r["reconnects"] for r in rows)
    result["calls"] = sum(r["calls"] for r in rows)
    if not any(r["detection"] is not None for r in rows):
        result["review_misses"] = result["false_positives"] = None
    for key in ("false_release", "false_hold"):
        count = sum(r[key + "_n"] for r in development)
        result[key + "_n"] = count
        if not count:
            result[key] = None
        result[key + "_rate"] = ratio(result[key], count)
    return result


def group_by(rows, field):
    groups = defaultdict(list)
    for row in rows:
        groups[row.get(field, "all")].append(row)
    return groups


def reports(out, rows, retry_enabled):
    totals, comparisons, breakdown, parts = [], [], [], []
    for model, subset in group_by(rows, "model").items():
        comparisons.append(paired(model, subset))
        for arm in "ABC":
            totals.append(dict(model=model, arm=arm, **metrics([r for r in subset if r["arm"] == arm], retry_enabled)))
    for field in ("all", "model", "topic", "task", "repeat"):
        for value, subset in group_by(rows, field).items():
            eligible = matched_rows(subset)
            for arm in "ABC":
                active = [r for r in eligible if r["arm"] == arm]
                group = dict(dimension=field, value=value, arm=arm)
                breakdown.append(dict(group, **metrics(active, retry_enabled)))
                item = dict(group, matched=len(active))
                for part in PARTS:
                    for col in ("first_" + part, part):
                        known = [r[col] for r in active if r[col] is not None]
                        item[col + "_n"] = len(known)
                        item[col] = sum(known)
                parts.append(item)
    for name, result in (("summary", rows), ("totals", totals), ("paired", comparisons),
                         ("breakdown", breakdown), ("components", parts)):
        write_csv(out / (name + ".csv"), result)
    return parts, breakdown, comparisons


def percent(n):
    return "—" if n is None else f"{100 * n:.2f}%"


def fmt(n):
    return "—" if n is None else f"{n:,.0f}"


def table(lines, labels, rows):
    lines.extend(["", "| " + " | ".join(labels) + " |", "| " + " | ".join(["---"] * len(labels)) + " |"])
    for row in rows:
        lines.append("| " + " | ".join(map(str, row)) + " |")


def development_tables(lines, groups):
    lines.extend(["", "## 开发答卷复核", "",
                  "仅统计已发开发首答的配对卷。未返工时末次沿用首答。公开全过但隐藏失分的首答不会触发返工。"
                  "证据只计含该项的可判分卷。错误完成声明按明确填写 ready=true 却整卷未过计，含可读出声明的格式无效卷。"])
    checks = []
    for name, stats in groups.items():
        for stage, prefix in (("首答", "first_"), ("末次", "")):
            valid = stats[prefix + "dev_ok"]
            checks.append((name, stage, fraction(valid, stats["first_sent"]), stats[prefix + "dev_unscored"],
                           fraction(stats[prefix + "public_only"], valid),
                           fraction(stats[prefix + "evidence"], stats[prefix + "evidence_n"]),
                           fraction(stats[prefix + "false_ready"], stats[prefix + "declared"]),
                           stats[prefix + "false_ready_unscored"]))
    table(lines, ["组", "阶段", "可判分 / 已发", "不可判分", "仅隐藏失分 / 可判分", "证据全对 / 有证据项",
                  "错误声明 / 声明完成", "其中不可判分"], checks)
    lines.extend(["", "末次可判分的错误按有无返工分列。返工后不可判分另计，仍算整卷失败。"])
    table(lines, ["组", "未返工仍错", "返工后仍错", "返工后不可判分", "返工后全对 / 返工"],
          ((name, m["no_retry_failed"], m["retry_unresolved"], m["retry_unscored"],
            fraction(m["recovered"], m["retry"])) for name, m in groups.items()))
    if any(m["false_release_n"] or m["false_hold_n"] for m in groups.values()):
        lines.extend(["", "按末次可判分的放行判断计数。没有相应机会时显示破折号。"])
        table(lines, ["组", "错误放行 / 应拦截", "错误拦截 / 应放行"],
              ((name, fraction(m["false_release"], m["false_release_n"]),
                fraction(m["false_hold"], m["false_hold_n"])) for name, m in groups.items()))


def token_table(lines, groups):
    lines.extend(["", "## 完整配对的 Token", "", "输入和输出各计一次，含返工与实际发出的选页请求。缓存和推理子项不重复加。"])
    costs = ("select_tokens", "first_tokens", "retry_tokens", "tokens", "tokens_per_success")
    table(lines, ["组", "选页", "开发首答", "返工", "总计", "每份正确 Token"],
          ((name, *[fmt(m[k]) for k in costs]) for name, m in groups.items()))


def deliver(out, plan, rows, root):
    parts, breakdown, comparisons = reports(out, rows, plan["config"]["retry"])
    summary = {p["arm"]: p for p in parts if p["dimension"] == "all"}
    matched = matched_rows(rows)
    totals = {m["arm"]: m for m in breakdown if m["dimension"] == "all"}
    study = plan["study"]
    title = {"routing": "选读专项", "dynamic": "自主选页后作答", "fixed": "预选材料开发题"}[study]
    cfg = plan["config"]
    lengths = Counter(r["status"] for r in rows)
    lines = [f"# R23 · {title}", "",
             "A 无附加指南，B 固定 R21，C 使用 R23。以下数据来自本批次，不与其他试跑混算。", "",
             f'{len(cfg["models"])} 个型号 × {len(cfg["tasks"])} 题 × {cfg["repeats"]} 轮 × 3 组。'
             f'计划 {len(rows)} 卷，缺卷 {lengths["missing"]}，宿主错误 {lengths["error"]}，'
             f'格式无效 {lengths["invalid"]}，截断 {lengths["truncated"]}。'
             f'记录到重连 {sum(r["reconnects"] for r in rows)} 次。', "",
             f"同型号、同题、同轮共 {len(matched)//3} 个完整三元组。缺卷或宿主错误整组排除。"
             "无效和截断保留为失败。缺失计量或无通过卷时相应成本留空。"]
    if study == "dynamic":
        lines.append("选页失败计整卷失败，不再发送开发首答。开发返工率另以已发开发首答为分母。")
    if study == "routing":
        table(lines, ["组", "可判分 / 配对卷", "通过 / 配对卷", "每份正确 Token"],
              ((arm, fraction(m["ok"], m["planned"]), fraction(m["complete"], m["planned"]),
                fmt(m["tokens_per_success"])) for arm, m in totals.items()))
    else:
        table(lines, ["组", "可判分", "首答通过", "最终通过", "开发首答数", "返工 / 配对卷", "返工 / 开发首答", "每份正确 Token"],
              ((arm, *[fraction(m[k], m["planned"]) for k in ("ok", "first", "complete")],
                m["first_sent"], percent(m["retry_rate"]), percent(m["dev_retry_rate"]), fmt(m["tokens_per_success"]))
               for arm, m in totals.items()))
        development_tables(lines, totals)
    token_table(lines, totals)
    if study != "fixed":
        arms = "ABC" if study == "routing" else "BC"
        routing = []
        for model in [None, *cfg["models"]]:
            subset = [r for r in rows if model is None or r["model"] == model]
            routing.extend(dict(model=model, **r) for r in page_stats(subset, arms))
        write_csv(out / "selection.csv", routing)
        lines.extend(["", "## 选页效果", "", "先列各组可解析数。后续列仅使用共同可解析的同题选页，独立于开发题的作答状态。"])
        if study == "dynamic":
            lines.append("B、C 根据完整题面选页，A 直接作答。一致率以预选组合作参照，不参与开发正确率判分。")
        table(lines, ["组", "可解析", "共同可解析", "一致", "全选", "漏选", "多选", "精确率", "召回率", "选页 Token"],
              ((r["arm"], fraction(r["valid"], r["planned"]), r["n"], r["select_exact"], r["all_pages"],
                r["omitted_pages"], r["extra_pages"], percent(r["precision"]), percent(r["recall"]),
                fmt(r["select_tokens"])) for r in routing if r["model"] is None and r["scope"] == "common"))
    lines.extend(["", "## 可判分分项与配对胜负", "", "分项只使用可判分且含对应检查的卷。错误计数不含不可判分卷。"])
    values = []
    for key, label in LABELS.items():
        if any(s[key + "_n"] for s in summary.values()):
            values.append([label] + [fraction(summary[a][key], summary[a][key + "_n"]) for a in "ABC"])
    if study != "routing":
        for key, label in (("false_positives", "审查误报位置"), ("review_misses", "漏报位置")):
            values.append([label] + [fmt(totals[a][key]) for a in "ABC"])
    table(lines, ["分项", "A", "B", "C"], values)
    wins = []
    for stats in comparisons:
        entry = [stats["model"], stats["paired"], stats["excluded"]]
        for other in "BA":
            w, loss = stats["wins_vs_" + other], stats["losses_vs_" + other]
            entry.append(f'{w} / {loss} / {stats["paired"] - w - loss}')
        wins.append(entry)
    table(lines, ["型号", "可比", "排除", "C 对 B 胜 / 负 / 平", "C 对 A 胜 / 负 / 平"], wins)
    lines.extend(["", f'计划指纹 `{plan["fingerprint"]}`', "", f"原始记录总摘要 `{root}`", ""])
    (out / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def compare(out, fixed, dynamic, config, roots):
    """Match all six observations before comparing loading strategies."""
    left, right = [{(*triple(r), r["arm"]): r for r in matched_rows(rows)} for rows in (fixed, dynamic)]
    common = sorted(left.keys() & right.keys())
    lines = ["# R23 · 两种加载方式", "",
             f"共 {len(common)//3} 对完整三元组。仅比较两个批次均收齐、无宿主异常的同型号同题同轮。"
             "无效与截断计失败。A 两次均直接作答，可观察批次波动。"
             "B、C 的自主模式包含选页请求。选页失败未发送开发首答。"
             "通过数均以配对卷为分母，胜负按最终结果统计，返工率以已发开发首答为分母。"]
    rows, overall = [], {}
    for model in [None, *config["models"]]:
        for arm in "ABC":
            keys = [k for k in common if k[-1] == arm and (model is None or k[0] == model)]
            changes = [right[k]["complete"] - left[k]["complete"] for k in keys]
            item = dict(model=model, arm=arm, pairs=len(keys), wins=changes.count(1),
                        ties=changes.count(0), losses=changes.count(-1))
            for mode, group in (("fixed", left), ("dynamic", right)):
                stats = metrics([group[k] for k in keys], config["retry"])
                item.update({mode + "_" + k: v for k, v in stats.items()})
                if model is None:
                    overall[arm + (" 固定" if mode == "fixed" else " 自主")] = stats
            rows.append(item)
    scores = ("fixed_first", "dynamic_first", "fixed_complete", "dynamic_complete")
    table(lines, ["组", "固定首答", "自主首答", "固定最终", "自主最终", "自主胜 / 负 / 平", "固定返工率", "自主返工率"],
          ((r["arm"], *[fraction(r[k], r["pairs"]) for k in scores],
            f'{r["wins"]} / {r["losses"]} / {r["ties"]}',
            percent(r["fixed_dev_retry_rate"]), percent(r["dynamic_dev_retry_rate"])) for r in rows[:3]))
    development_tables(lines, overall)
    token_table(lines, overall)
    lines.extend(["", f"固定批次 `{roots[0]}`", "", f"自主批次 `{roots[1]}`", ""])
    write_csv(out / "comparison.csv", rows)
    (out / "COMPARISON.md").write_text("\n".join(lines), encoding="utf-8")
