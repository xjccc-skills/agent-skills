"""Keep preflight, leave-one-out and development evidence in separate reports."""
from collections import defaultdict
import re

from materials27 import ARMS, MODES, PROBES, SUITES
from report23 import fmt, table, triple
from report26 import compare as paired_changes, matched, metrics as base_metrics
from report24 import render, splits
from scoring import write_csv, measured_sum, ratio

TITLES = dict(main="三组对照", impact="独立贡献", probe="工具读页预检")
LABELS = dict(original="原六题", previous="R24 新增", next="R26 新增", full="R27 新增", engineering="工程任务", plus="R25 新增", probe="独立选读", impact="独立贡献")
DESCRIPTIONS = dict(
    main="A 仅公共题面，B 冻结 R26，C 为 R27。不同题库分开统计。",
    impact="C 包含全部三个入口。D 去掉交付，R 去掉审查，T 去掉团队。右组 C 相对各移除组。",
    probe="P 规定读页，N 自主选页。成功需要读页记录和页内校验码都正确。仅用于诊断，不计入开发成绩。")


def metrics(rows, retry):
    result = base_metrics(rows, retry)
    for prefix in ("first_", ""):
        for part in ("compliant", "scope", "diagnosis", "repair"):
            key = prefix + part
            scored = [r[key] for r in rows if r[key] is not None]
            result[key + "_n"] = len(scored)
            result[key] = sum(scored)
            result[key + "_rate"] = ratio(sum(scored), len(scored))
        for issue in ("ast_limit", "length_limit", "fields", "fields_or_expression"):
            result[prefix + issue] = sum(r[prefix + "issue"] == issue for r in rows)
    for prefix in ("first_", "retry_", ""):
        for name in ("input_tokens", "output_tokens", "cached_input_tokens", "uncached_input_tokens", "reasoning_output_tokens"):
            key = prefix + name
            result[key] = measured_sum(r[key] for r in rows if r[(prefix or "first_") + "sent"])
    return result


def compare(groups, modes, study):
    """Within each matched pair separate exact repeats from changed inputs."""
    index = {mode + "-" + arm: {triple(r): r for r in rows} for (mode, arm), rows in groups.items()}
    for result in paired_changes(groups, modes, study):
        left, right = index[result["left"]], index[result["right"]]
        pairs = left.keys() & right.keys()
        same = {k for k in pairs if left[k]["input_sha256"] == right[k]["input_sha256"]}
        result["identical_pairs"] = len(same)
        result["identical_flips"] = sum(left[k]["first"] != right[k]["first"] for k in same)
        for label, keys in (("identical", same), ("different", pairs - same)):
            a, b = [measured_sum(rows[k]["tokens"] for k in keys) for rows in (left, right)]
            result[label + "_token_change"] = b - a if None not in (a, b) else None
        yield result


def variability(rows):
    groups = defaultdict(list)
    for row in rows:
        if row["first_status"] not in ("error", "missing"):
            groups[row["model"], row["task"], row["arm"], row["input_sha256"]].append(row)
    for (model, task, arm, _), group in groups.items():
        if len(group) > 1:
            count = sum(r["first"] for r in group)
            yield model, task, arm, len(group), count, int(0 < count < len(group))


def header(plan):
    cfg = plan["config"]
    reused = sum(bool(r["reuse_of"]) for r in plan["trials"])
    strategy = (f"快速复核，{reused} 卷只引用相同材料。仅统计实发任务，逐对取交集，不能视为完整独立盲测。"
                if cfg["quick"] else "严格盲测，按同型号、同题、同轮完整配对。")
    rev, env = cfg["revision"], cfg["environment"]
    # CLI version strings are external text. Do not paste arbitrary host output into Markdown.
    version = re.sub(r"[^\w. +:/-]", "", str(env.get("version", "未知")))[:90]
    state = {True: "有未提交改动", False: "干净", None: "未检测到 Git"}[rev["dirty"]]
    return [f'# R27 · {TITLES[cfg["study"]]}', "", DESCRIPTIONS[cfg["study"]], "",
            f'提交 `{rev["head"] or "未知"}`，{state}。计划摘要 `{plan["fingerprint"]}`。'
            "各程序、指南和题面摘要见 plan.json。", "",
            f'宿主 `{cfg["host"]}`，版本 `{version}`，请求型号 ' + "、".join(f"`{m}`" for m in cfg["models"])
            + f'，推理档位 `{cfg["effort"] or "宿主默认"}`，每题 {cfg["repeats"]} 轮。'
            + (f'每次尝试共用输出预算 {cfg["max_output"]}。' if cfg["host"] == "ollama" else ""), "",
            f'模式 `{cfg["mode"]}`，读页策略 `{cfg["reader"]}`。local 指本地规则预载，tool 允许首答同会话选读。'
            "零读页无法证明工具可用。字节为材料体积，宿主用量含工具交互，无法单独归因的部分不估算。", "",
            strategy, "",
            ("收窄菜单测试路由与模型的联合表现。未挂工具的负例不能证明模型会主动跳过。" if cfg["guarded"] else "工具预检开放全部专题。")
            if cfg["study"] == "probe" else "格式通过表示可评分。编辑范围、诊断和修复按各自有判据的卷统计。", "",
            "总量含返工。缺失计量不补零，计量不全时已知的分段用量单列。"
            + ("返工率按已发首答计算。" if cfg["retry"] else "未启用返工。"),
            "", "### 全批次可观测用量", ""]


def deliver(out, plan, rows, root):
    cfg = plan["config"]
    study, modes = cfg["study"], MODES[cfg["mode"]]
    arms = ARMS[study]
    lines = header(plan)
    totals, breakdown, pairs = [], [], []
    per_model = defaultdict(list)
    for r in rows:
        per_model[r["model"], r["arm"]].append(r)
    table(lines, ["型号", "组", "已计量/已发尝试", "完整计量 Token", "部分计量 Token", "工具读页", "跳过", "读页未核实", "宿主异常", "缺卷"],
          ((model, arm, f'{s["measured"]}/{s["attempts"]}', fmt(s["measured_tokens"]), fmt(s["partial_tokens"]), s["read"],
            s["skipped"], s["unverified"], s["error"], s["missing"])
           for (model, arm), group in per_model.items() for s in [metrics(group, cfg["retry"])]))
    if study == "probe":
        lines.extend(["", "### 分型号读页验证（含未配对卷）", ""])
        table(lines, ["型号", "组", "首答通过/计划", "要求读页且通过/要求读页", "无须读页且通过/无须读页", "未提供工具的负例", "无效", "截断"],
              ((m, a, f'{sum(r["first"] for r in g)}/{len(g)}',
                *[f'{sum(r["first"] for r in sub)}/{len(sub)}' if sub else "—" for sub in
                  ([r for r in g if bool(PROBES[r["task"]][1]) == flag] for flag in (True, False))],
                sum(not PROBES[r["task"]][1] and r["read_state"] == "not_offered" for r in g),
                sum(r["first_status"] == "invalid" for r in g), sum(r["first_status"] == "truncated" for r in g))
               for (m, a), g in per_model.items()))
    for suite in dict.fromkeys(r["suite"] for r in rows):
        planned = [r for r in rows if r["suite"] == suite]
        good = ([r for r in planned if r["status"] not in ("missing", "error")] if cfg["quick"]
                else list(matched(planned, modes, arms)))
        size = len(arms) * len(modes)
        task_count = len({r["task"] for r in planned})
        total = len(SUITES[suite]) if suite in SUITES else len(PROBES) if suite == "probe" else task_count
        coverage = (f"快速复核，独立任务 {len(planned)} 卷，可用 {len(good)} 卷，" if cfg["quick"] else
                    f"完整配对 {len(good)//size}/{len(planned)//size}，计划 {len(planned)} 卷，")
        lines.extend(["", f"## {LABELS[suite]}（{task_count}/{total} 题）", "",
                      coverage +
                      f'宿主异常 {sum(r["status"] == "error" for r in planned)}，'
                      f'缺卷 {sum(r["status"] == "missing" for r in planned)}，'
                      f'首答无效 {sum(r["first_status"] == "invalid" for r in planned)}，'
                      f'首答截断 {sum(r["first_status"] == "truncated" for r in planned)}，'
                      f'末次无效 {sum(r["status"] == "invalid" for r in planned)}，'
                      f'末次截断 {sum(r["status"] == "truncated" for r in planned)}。', ""])
        good_ids = {r["id"] for r in good}
        for dim, val, group in splits(planned):
            tags = dict(suite=suite, dimension=dim, value=val)
            groups, summary = {}, []
            for mode in modes:
                for arm in arms:
                    eligible = [r for r in group if (r["mode"], r["arm"]) == (mode, arm)]
                    valid = [r for r in eligible if r["id"] in good_ids]
                    groups[mode, arm] = valid
                    label = dict(tags, mode=mode, arm=arm)
                    if dim in ("all", "model"):
                        totals.append(dict(label, **metrics(eligible, cfg["retry"])))
                    summary.append(dict(label, **metrics(valid, cfg["retry"])))
            breakdown.extend(summary)
            if dim == "block":
                continue
            changes = [dict(tags, **c) for c in compare(groups, modes, study)]
            pairs.extend(changes)
            if dim == "all":
                if cfg["quick"]:
                    table(lines, ["实际模式 / 组", "可用", "首答通过", "最终通过", "返工", "总 Token"],
                          ((r["mode"] + " " + r["arm"], r["planned"], r["first"], r["complete"],
                            r["retry"], fmt(r["tokens"])) for r in summary))
                    table(lines, ["左组", "右组", "实发配对", "首答胜 / 负 / 平", "最终胜 / 负 / 平"],
                          ((r["left"], r["right"], r["pairs"],
                            f'{r["first_wins"]} / {r["first_losses"]} / {r["first_ties"]}',
                            f'{r["wins"]} / {r["losses"]} / {r["ties"]}') for r in changes))
                else:
                    render(lines, summary, changes, modes)
                table(lines, ["模式 / 组", "入口字节", "预载字节", "工具正文字节", "首答输入 Token", "首答输出 Token"],
                      ((r["mode"] + " " + r["arm"], fmt(r["entry_bytes"]), fmt(r["preload_bytes"]),
                        fmt(r["tool_bytes"]), fmt(r["first_input_tokens"]), fmt(r["first_output_tokens"]))
                       for r in summary))
    if study != "probe":
        lines.extend(["", "## 首答分项与输入用量（全量）", ""])
        table(lines, ["题库", "模式/组", "格式通过", "编辑范围", "诊断通过", "修复通过", "节点超限", "已缓存输入", "未缓存输入"],
              ((LABELS[r["suite"]], r["mode"] + "/" + r["arm"],
                *[f'{r[k]}/{r[k + "_n"]}' if r[k + "_n"] else "—"
                  for k in ("first_compliant", "first_scope", "first_diagnosis", "first_repair")],
                r["first_ast_limit"], fmt(r["first_cached_input_tokens"]), fmt(r["first_uncached_input_tokens"]))
               for r in totals if r["dimension"] == "all"))
        if study == "main" and "demand" in modes:
            lines.extend(["", "## C 组按需加载（已发首答）", ""])
            table(lines, ["级别", "实发", "首答通过", "返工", "入口字节", "预载字节", "提供工具", "实读", "首答 Token"],
                  ((level, len(sub), sum(r["first"] for r in sub), sum(r["retry"] for r in sub),
                    sum(r["entry_bytes"] for r in sub), sum(r["preload_bytes"] for r in sub),
                    sum(r["tool_offered"] for r in sub), sum(r["read_calls"] for r in sub),
                    fmt(measured_sum(r["first_tokens"] for r in sub)))
                   for level in ("L0", "L1", "L2", "L3")
                   if (sub := [r for r in rows if r["level"] == level and r["first_sent"]])))
        groups = list(variability(rows))
        lines.extend(["", "## 同材料重复首答", "",
                      f"同型号、同题、同组、相同题面与工具正文共 {len(groups)} 组实发重复材料，"
                      f"其中 {sum(g[-1] for g in groups)} 组出现通过与失败并存。仅列出现波动的组。", ""])
        table(lines, ["型号", "题目", "组", "首答数", "通过数"], (g[:-1] for g in groups if g[-1]))
    if cfg["quick"]:
        lines.extend(["", "## 相同材料引用", "", "只发来源卷。引用关系也保存在 plan.json 的 reuse_of 字段。"])
        table(lines, ["型号", "题目", "轮", "模式/组", "来源卷"],
              ((r["model"], r["task"], r["repeat"], r["mode"] + "/" + r["arm"], r["reuse_of"])
               for r in plan["trials"] if r["reuse_of"]))
    lines.extend(["", "## 失分和异常", "", "首答或末次未通过的卷如下。空表表示全部通过。"])
    table(lines, ["型号", "题目", "轮", "模式/组", "首答问题", "返工触发", "末次问题"],
          ((r["model"], r["task"], r["repeat"], r["mode"] + "/" + r["arm"],
            r["host_error"] or r["first_issue"] or (r["first_failures"] if r["first_status"] == "ok" else r["first_status"]),
            r["retry_reason"] or "—", "通过" if r["complete"] else r["retry_error"] or r["issue"] or
            (r["last_failures"] if r["status"] == "ok" else r["status"]))
           for r in rows if not r["first"] or not r["complete"]))
    lines.extend(["", f'封存摘要 `{root}`', ""])
    for filename, data in (("summary", rows), ("totals", totals), ("breakdown", breakdown), ("comparison", pairs)):
        write_csv(out / (filename + ".csv"), data)
    (out / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
