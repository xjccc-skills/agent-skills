"""Report verified trials. Every comparison stays inside one stage and one model."""
from collections import defaultdict
from itertools import product

import bootstrap29
from materials28 import MODES, PROBES, REMOVED
from materials29 import ARMS
from report23 import fmt, group_by, percent, table, triple
from report24 import fraction
from report26 import differences, matched
from report28 import DESCRIPTIONS, comparisons as prior_comparisons, metrics, render, token_delta
from scoring import ratio, write_csv

GROUPS = {**DESCRIPTIONS,
          "main": "A 仅公共题面，B 冻结 R27，V 冻结 R28 原版 f65fc7a，C 为当前版本。"}
ACCOUNTING = ("planned", "unissued", "first_unknown", "retry_unknown", "missing", "error",
              "first_invalid", "first_truncated", "invalid", "truncated", "first_sent", "retry_sent",
              "measured", "attempts", "measured_tokens", "partial_tokens", "tokens")


def observations(rows, retry):
    stats = metrics(rows, retry)
    for status in ("invalid", "truncated"):
        stats["first_" + status] = sum(r["first_status"] == status for r in rows)
    # A separate diagnostic. Invalid and truncated papers still fail the primary score.
    stats["first_behavior_rate"] = ratio(stats["first"], stats["first_dev_ok"])
    stats["behavior_rate"] = ratio(stats["complete"], stats["dev_ok"])
    inputs = defaultdict(list)
    for row in rows:
        if row["first_status"] not in ("missing", "error"):
            inputs[row["task"], row["input_sha256"]].append(row["first"])
    repeats = [values for values in inputs.values() if len(values) > 1]
    stats["repeated_inputs"] = len(repeats)
    stats["flipped_inputs"] = sum(min(values) != max(values) for values in repeats)
    stats["flip_rate"] = ratio(stats["flipped_inputs"], len(repeats))
    return stats


def error_changes(left, right, common):
    """Only compare errors if both answers could be evaluated on that criterion."""
    result = {}
    for prefix in ("first_", ""):
        reviews = [k for k in common if left[k][prefix + "review_scored"] and right[k][prefix + "review_scored"]]
        result[prefix + "review_pairs"] = len(reviews)
        for name in ("review_misses", "false_positives"):
            field = prefix + name
            result[field + "_change"] = sum(right[k][field] - left[k][field] for k in reviews) if reviews else None
        field = prefix + "scope"
        scopes = [k for k in common if left[k][field] is not None and right[k][field] is not None]
        result[field + "_pairs"] = len(scopes)
        # The input flag is a pass, while this output counts violations.
        result[field + "_violations_change"] = sum(left[k][field] - right[k][field] for k in scopes) if scopes else None
    return result


def comparisons(groups, modes, study):
    controls = list(prior_comparisons(modes, study))
    if study == "main":
        controls.extend(((m, "V"), (m, "C")) for m in modes)
        if len(modes) == 2:
            controls.extend((("fixed", "V"), ("demand", a)) for a in "VC")
    index = {key: {triple(r): r for r in rows} for key, rows in groups.items()}
    for control, candidate in controls:
        left, right = index[control], index[candidate]
        common = left.keys() & right.keys()
        same = {k for k in common if left[k]["input_sha256"] == right[k]["input_sha256"]}
        yield dict(left="-".join(control), right="-".join(candidate),
                   **differences(groups[control], groups[candidate]), identical_pairs=len(same),
                   identical_flips=sum(left[k]["first"] != right[k]["first"] for k in same),
                   identical_token_change=token_delta(left, right, same, "tokens"),
                   different_token_change=token_delta(left, right, common - same, "tokens"),
                   first_token_change=token_delta(left, right, common, "first_tokens"),
                   retry_token_change=token_delta(left, right, common, "retry_tokens"),
                   removed_skill=REMOVED.get(control[1], "") if candidate[1] == "C" else "",
                   **error_changes(left, right, common))


def measures(plan, rows, *, details=False):
    """Keep the original receipt ledger alongside comparable rows, never merge hosts or models."""
    cfg = plan["config"]
    study, modes = cfg["study"], MODES[cfg["mode"]]
    arms = ARMS[study]
    totals, breakdown, pairs = [], [], []
    for model, cohort in group_by(rows, "model").items():
        if cfg["quick"]:
            valid = [r for r in cohort if r["status"] not in ("error", "missing")]
        else:
            valid = list(matched(cohort, modes, arms))
        base = dict(stage=cfg["stage"], model=model, host=cfg["host"], reader=cfg["reader"])
        for dimension in (("all", "suite", "task", "repeat", "topic") if details else ("all",)):
            # Keep empty strata when the model has no complete blocks.
            strata = group_by(valid, dimension)
            for value, subset in group_by(cohort, dimension).items():
                tags = dict(base, dimension=dimension, value=value)
                groups = {(mode, arm): [] for mode, arm in product(modes, arms)}
                for row in strata[value]:
                    groups[row["mode"], row["arm"]].append(row)
                for (mode, arm), usable in groups.items():
                    label = dict(tags, mode=mode, arm=arm)
                    cells = dict(label, **observations(usable, cfg["retry"]))
                    if dimension == "all":
                        scheduled = [r for r in subset if r["mode"] == mode and r["arm"] == arm]
                        full = observations(scheduled, cfg["retry"])
                        totals.append(dict(label, **full))
                        cells.update({"all_" + k: full[k] for k in ACCOUNTING})
                    breakdown.append(cells)
                for pair in comparisons(groups, modes, study):
                    rate = ratio(pair["identical_flips"], pair["identical_pairs"])
                    pairs.append(dict(tags, **pair, identical_flip_rate=rate))
    return totals, breakdown, pairs


def trace(lines, totals):
    table(lines, ["型号", "加载/组", "应收首答", "未签发", "首答未知", "返工未知", "宿主异常", "已计量/回执",
                  "已知小计", "部分计量", "总 Token"],
          ((s["model"], s["mode"] + "/" + s["arm"], s["planned"], s["unissued"], s["first_unknown"],
            s["retry_unknown"], s["error"], fraction(s["measured"], s["attempts"]), fmt(s["measured_tokens"]),
            fmt(s["partial_tokens"]), fmt(s["tokens"])) for s in totals if s["planned"]))


def diagnostics(lines, summaries):
    table(lines, ["型号", "加载/组", "首答通过", "最终通过", "返工率", "末答合规", "无效/截断",
                  "合规后通过", "首答范围", "首答翻转/重复输入", "每份正确 Token"],
          ((s["model"], s["mode"] + "/" + s["arm"], fraction(s["first"], s["planned"]),
            fraction(s["complete"], s["planned"]), percent(s["retry_rate"]),
            fraction(s["compliant"], s["compliant_n"]), f'{s["invalid"]}/{s["truncated"]}' if s["planned"] else "—",
            fraction(s["complete"], s["dev_ok"]), fraction(s["first_scope"], s["first_scope_n"]),
            fraction(s["flipped_inputs"], s["repeated_inputs"]), fmt(s["tokens_per_success"]))
           for s in summaries if s["planned"] or s["all_planned"]))


def probe_counts(rows):
    for model, cohort in group_by(rows, "model").items():
        for arm, group in group_by(cohort, "arm").items():
            scores = []
            for needed in (True, False):
                subset = [r for r in group if bool(PROBES[r["task"]][1]) == needed]
                scores.append(fraction(sum(r["first"] for r in subset), len(subset)))
            absent = sum(not PROBES[r["task"]][1] and r["read_state"] == "not_offered" for r in group)
            yield model, arm, *scores, absent


def deliver(out, plan, rows, root):
    cfg = plan["config"]
    totals, breakdown, pairs = measures(plan, rows, details=True)
    strategy = ("快速复核。只比较双方实发可用的交集。引用格不重计。"
                if cfg["quick"] else "严格盲测。缺卷或宿主异常使同型号、同题、同轮的整个对照块退出比较。")
    lines = [f'# R29 · {cfg["stage"]}', "", GROUPS[cfg["study"]], "",
             f'计划 `{plan["fingerprint"]}`，宿主 `{cfg["host"]}`，读页 `{cfg["reader"]}`，共 {cfg["repeats"]} 轮。',
             "", strategy + "无效和截断计失败。缺失计量或无分母显示为横线。", "",
             "## 全量计量", "",
             "回执含宿主错误。已知小计和部分计量单列。缺回执时无法确认请求是否送达。"]
    trace(lines, totals)
    if cfg["study"] == "probe":
        lines.extend(["", "须读与无需读均按计划卷统计。未提供工具的负例无法验证模型主动跳过读页。"])
        table(lines, ["型号", "组", "须读通过", "无需读通过", "无工具负例"], probe_counts(rows))
    lines.extend(["", "## 可比较答卷", "",
                  "同组、同加载、同题且输入摘要相同的多次首答，只要出现过不同成败就记一组翻转。"])
    overall = [s for s in breakdown if s["dimension"] == "all"]
    diagnostics(lines, overall)
    if cfg["study"] != "probe":
        lines.extend(["", "首答诊断按各自判据统计。节点超限已计入无效。漏报和误报均按错误条数计算。"])
        table(lines, ["型号", "加载/组", "合规", "无效", "截断", "节点超限", "诊断通过", "修复通过",
                      "审查卷数", "漏报", "误报"],
              ((s["model"], s["mode"] + "/" + s["arm"], fraction(s["first_compliant"], s["first_compliant_n"]),
                s["first_invalid"], s["first_truncated"], s["first_ast_limit"],
                fraction(s["first_diagnosis"], s["first_diagnosis_n"]),
                fraction(s["first_repair"], s["first_repair_n"]), s["first_review_scored"],
                fmt(s["first_review_misses"]), fmt(s["first_false_positives"])) for s in overall if s["planned"]))
    for model, group in group_by(overall, "model").items():
        lines.extend(["", f"### {model}", ""])
        render(lines, group, [p for p in pairs if p["model"] == model and p["dimension"] == "all"])
    lines.extend(["", f"记录根 `{root}`", ""])
    for filename, data in (("summary", rows), ("totals", totals), ("breakdown", breakdown), ("comparison", pairs)):
        write_csv(out / (filename + ".csv"), data)
    (out / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def usage(out, batches):
    """Include preflight, errors and dropped pairs when reporting actual model usage."""
    fields = ("planned", "first_sent", "retry_sent", "first_unknown", "retry_unknown",
              "unissued", "measured", "attempts", "measured_tokens", "partial_tokens",
              "first_tokens", "retry_tokens", "tokens", "error", "missing")
    stages = {stage: rows for stage, (_, rows, _) in batches.items()}
    stages["total"] = [r for rows in stages.values() for r in rows]
    ledger = []
    for stage, rows in stages.items():
        for model, group in group_by(rows, "model").items():
            totals = metrics(group, True)
            ledger.append(dict(stage=stage, model=model, **{k: totals[k] for k in fields}))
    write_csv(out / "usage.csv", ledger)
    lines = ["## 全流程用量", "",
             "按型号计入预检、各阶段实际回执与未配对答卷。总量未知时只列已知小计。"
             "工具部分计量单列。[分阶段用量](usage.csv) 的 total 行已经包含各阶段。"]
    table(lines, ["型号", "首答回执", "返工回执", "首答未知", "返工未知", "已计量/回执", "已知小计", "部分计量", "总 Token"],
          ((s["model"], s["first_sent"], s["retry_sent"], s["first_unknown"], s["retry_unknown"],
            fraction(s["measured"], s["attempts"]), fmt(s["measured_tokens"]), fmt(s["partial_tokens"]),
            fmt(s["tokens"])) for s in ledger if s["stage"] == "total"))
    return lines


def summarize(out, batches):
    """Recompute from verified rows even if exported CSVs were modified or deleted."""
    lines = ["# R29 · 本地模型对照", "", "[能力预检](PREFLIGHT.md) · [预检明细](preflight.csv) · "
             "[分型号结果](models.csv) · [配对比较](pairs.csv)", "",
             "各阶段独立。不得合并重叠题目或不同型号的样本。空分母及未知计量显示为横线。"
             "无效或截断计失败，合规后通过率仅供诊断。首答翻转按同一条件下成败不一的重复输入组计。"]
    lines.extend(["", *usage(out, batches)])
    models, effects = [], []
    for stage, (plan, rows, root) in batches.items():
        if stage == "check":
            continue
        _, summaries, pairs = measures(plan, rows)
        models.extend(summaries)
        effects.extend(pairs)
        lines.extend(["", f"## [{stage}]({stage}/REPORT.md)", "", GROUPS[plan["config"]["study"]], "",
                      "以下为可比较答卷。阶段报告列出全量计量和异常。"])
        diagnostics(lines, summaries)
        if plan["config"]["study"] == "impact":
            lines.extend(["", "每次移除一份技能正文。胜负和差值均从保留该技能的一侧计算。详见 pairs.csv 中双方均可判定的漏报、误报和越界次数变化。"])
            table(lines, ["型号", "移除组", "移除技能", "配对", "首答胜/负/平", "最终胜/负/平", "返工次数差", "Token 差"],
                  ((p["model"], p["left"], p["removed_skill"], p["pairs"],
                    f'{p["first_wins"]}/{p["first_losses"]}/{p["first_ties"]}',
                    f'{p["wins"]}/{p["losses"]}/{p["ties"]}', p["retry_change"], fmt(p["change"]))
                   for p in pairs if p["removed_skill"] and p["pairs"]))
        lines.extend(["", f"记录根 `{root}`"])
    write_csv(out / "models.csv", models)
    write_csv(out / "pairs.csv", effects)
    (out / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
