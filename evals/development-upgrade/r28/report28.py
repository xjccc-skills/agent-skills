"""Separate issued costs, comparable answers and matched changes for each model."""
from collections import defaultdict
import re

from materials28 import ARMS, MODES, PROBES, REMOVED
from report23 import fmt, table, triple
from report24 import splits, fraction
from report26 import differences, matched
from report27 import TITLES, metrics as prior_metrics, variability
from scoring import measured_sum, write_csv

DESCRIPTIONS = {
    "main": "A 仅题面，B 冻结上一版，C 为本版。固定与按需分列。汇总包含下方分层，勿相加。",
    "impact": "C 同时加载三个入口。D 移除交付，R 移除审查，T 移除团队。比较材料对答卷的影响，未测实际并行执行。",
    "probe": "P 指定读页集合，N 自主选页。实读与校验码同时正确才算通过。单独统计，不计开发得分。",
}
LABELS = dict(overall="本批汇总", original="原六题", previous="R24", plus="R25", next="R26",
              hard="R27 开发", legacy="R27 工程", edge="R28 开发", projects="R28 工程",
              impact="独立贡献", probe="读页预检")


def comparisons(modes, study):
    target = "N" if study == "probe" else "C"
    for mode in modes:
        for arm in ARMS[study]:
            if arm != target:
                yield (mode, arm), (mode, target)
    if len(modes) == 2:
        for arm in ARMS[study]:
            yield ("fixed", arm), ("demand", arm)
        # A demand is often only a reference. Compare real fixed controls with real demand answers.
        if study == "main":
            for arm in "AB":
                yield ("fixed", arm), ("demand", "C")


def metrics(rows, retry):
    result = prior_metrics(rows, retry)
    for key in ("unissued", "first_unknown", "retry_unknown"):
        result[key] = sum(r[key] for r in rows)
    # Prior totals sum only phases with receipts. Keep measured_tokens as the
    # observed subtotal when a phase or a whole trial may be missing.
    if result["first_unknown"]:
        result["first_seconds"] = None
    for prefix, unknown in (("first_", result["first_unknown"]), ("retry_", result["missing"]),
                            ("", result["missing"])):
        if unknown:
            for key in ("tokens", "input_tokens", "output_tokens", "cached_input_tokens",
                        "uncached_input_tokens", "reasoning_output_tokens"):
                result[prefix + key] = None
    if not result["missing"] and result["first_sent"] and not result["retry_sent"]:
        result["retry_tokens"] = 0
    return result


def token_delta(left, right, keys, field):
    def total(rows):
        # An absent retry costs zero. An unmetered attempt has unknown cost.
        return measured_sum(0 if field == "retry_tokens" and not rows[k]["retry_sent"] else rows[k][field]
                            for k in keys)

    a, b = total(left), total(right)
    return None if a is None or b is None else b - a


def compare(groups, modes, study):
    index = {group: {triple(r): r for r in rows} for group, rows in groups.items()}
    for control, candidate in comparisons(modes, study):
        left, right = index[control], index[candidate]
        common = left.keys() & right.keys()
        same = {k for k in common if left[k]["input_sha256"] == right[k]["input_sha256"]}
        yield dict(left="-".join(control), right="-".join(candidate),
                   **differences(groups[control], groups[candidate]),
                   identical_pairs=len(same),
                   identical_flips=sum(left[k]["first"] != right[k]["first"] for k in same),
                   identical_token_change=token_delta(left, right, same, "tokens"),
                   different_token_change=token_delta(left, right, common - same, "tokens"),
                   first_token_change=token_delta(left, right, common, "first_tokens"),
                   retry_token_change=token_delta(left, right, common, "retry_tokens"),
                   removed_skill=REMOVED.get(control[1], "") if candidate[1] == "C" else "")


def header(plan, rows):
    cfg = plan["config"]
    rev = cfg["revision"]
    state = {True: "有未提交改动", False: "干净", None: "未检测到 Git"}[rev["dirty"]]
    version = re.sub(r"[^\w. +:/-]", "", str(cfg["environment"].get("version", "未知")))[:90]
    shared = len(plan["trials"]) - len(rows)
    plan_type = (f"快速复核。{shared} 格引用同组相同材料。比较只取两侧实发且可用的交集。"
                 if cfg["quick"] else "严格盲测。只比较同型号、同题、同轮且完整的对照块。")
    lines = [f'# R28 · {TITLES[cfg["study"]]}', "", DESCRIPTIONS[cfg["study"]], "",
             f'提交 `{rev["head"] or "未知"}`，{state}。计划 `{plan["fingerprint"]}`。',
             f'宿主 `{cfg["host"]}`，版本 `{version}`，推理档位 `{cfg["effort"] or "宿主默认"}`，'
             f'{cfg["repeats"]} 轮，加载 `{cfg["mode"]}`，读页 `{cfg["reader"]}`。', "",
             plan_type + "宿主异常和缺卷只列入全量。格式无效和截断计失败。"
             + ("允许一次公开返工。" if cfg["retry"] else "未启用返工。"), "",
             "用量包含工具交互和返工。缺失计量显示为横线，缓存输入和推理输出不重复累加。"
             "同材料引用详见 plan.json。", "", "## 全批次记录", "",
             "回执数含宿主错误和手工答卷。签发后缺首答回执或应返工却缺返工回执时，"
             "该阶段是否实际请求及消耗未知。", ""]
    buckets = defaultdict(list)
    for row in rows:
        buckets[row["model"], row["mode"], row["arm"]].append(row)
    table(lines, ["型号", "加载", "组", "已计量/回执", "未签发", "首答未知", "返工未知",
                  "已计量 Token", "部分 Token", "实读", "跳过", "未核实", "异常", "缺卷"],
          ((m, mode, a, fraction(s["measured"], s["attempts"]), s["unissued"], s["first_unknown"], s["retry_unknown"],
            fmt(s["measured_tokens"]), fmt(s["partial_tokens"]),
            s["read"], s["skipped"], s["unverified"], s["error"], s["missing"])
           for (m, mode, a), group in buckets.items() for s in [metrics(group, cfg["retry"])]))
    if cfg["study"] == "probe":
        lines.extend(["", "收窄菜单。未挂工具的负例无法证明模型主动跳过。" if cfg["guarded"] else "开放全部七页菜单。"])
        table(lines, ["型号", "组", "须读且通过/须读", "不读且通过/不须读", "未挂工具的负例"],
              ((m, a, *[fraction(sum(r["first"] for r in sub), len(sub)) for sub in
                        ([r for r in g if bool(PROBES[r["task"]][1]) == flag] for flag in (True, False))],
                sum(not PROBES[r["task"]][1] and r["read_state"] == "not_offered" for r in g))
               for (m, _, a), g in buckets.items()))
    return lines


def render(lines, summary, changes):
    table(lines, ["加载 / 组", "首答", "最终", "返工", "首答 Token", "返工 Token", "总 Token", "每份正确 Token"],
          ((s["mode"] + "/" + s["arm"], fraction(s["first"], s["planned"]), fraction(s["complete"], s["planned"]),
            s["retry"], fmt(s["first_tokens"]), fmt(s["retry_tokens"]), fmt(s["tokens"]), fmt(s["tokens_per_success"]))
           for s in summary if s["planned"]))
    lines.extend(["", "下表按右侧相对左侧计算。负值表示节省。"])
    table(lines, ["左侧", "右侧", "配对", "首答胜 / 负 / 平", "最终胜 / 负 / 平", "首答差", "返工差", "总 Token 差"],
          ((p["left"], p["right"], p["pairs"], f'{p["first_wins"]} / {p["first_losses"]} / {p["first_ties"]}',
            f'{p["wins"]} / {p["losses"]} / {p["ties"]}', fmt(p["first_token_change"]),
            fmt(p["retry_token_change"]), fmt(p["change"])) for p in changes if p["pairs"]))


def deliver(out, plan, rows, root):
    cfg = plan["config"]
    study, modes = cfg["study"], MODES[cfg["mode"]]
    arms = ARMS[study]
    lines = header(plan, rows)
    totals, breakdown, pairs = [], [], []
    usable = ([r for r in rows if r["status"] not in ("error", "missing")] if cfg["quick"]
              else matched(rows, modes, arms))
    good = {r["id"] for r in usable}
    suites = defaultdict(list)
    if study == "main":
        suites["overall"] = rows
    for r in rows:
        suites[r["suite"]].append(r)
    for suite, subset in suites.items():
        lines.extend(["", f"## {LABELS[suite]}（{len({r['task'] for r in subset})} 题）", ""])
        for dim, val, group in splits(subset):
            if suite == "overall" and dim not in ("model", "all"):
                continue
            tags = dict(suite=suite, dimension=dim, value=val)
            groups, summary = {}, []
            for mode in modes:
                for arm in arms:
                    eligible = [r for r in group if (r["mode"], r["arm"]) == (mode, arm)]
                    valid = [r for r in eligible if r["id"] in good]
                    groups[mode, arm] = valid
                    label = dict(tags, mode=mode, arm=arm)
                    if dim in ("all", "model"):
                        totals.append(dict(label, **metrics(eligible, cfg["retry"])))
                    summary.append(dict(label, **metrics(valid, cfg["retry"])))
            breakdown.extend(summary)
            if dim == "block":
                continue
            changes = [dict(tags, **p) for p in compare(groups, modes, study)]
            pairs.extend(changes)
            if dim == "all" or (dim == "model" and len(cfg["models"]) > 1 and suite in ("overall", "impact", "probe")):
                if dim == "model":
                    lines.extend(["", f"### {val}", ""])
                render(lines, summary, changes)
    if study != "probe":
        lines.extend(["", "## 可比较卷的首答诊断", ""])
        table(lines, ["题库", "加载/组", "格式", "范围", "诊断", "修复", "节点超限", "漏报", "误报", "未缓存输入"],
              ((LABELS[s["suite"]], s["mode"] + "/" + s["arm"],
                *[fraction(s[k], s[k + "_n"]) for k in ("first_compliant", "first_scope", "first_diagnosis", "first_repair")],
                s["first_ast_limit"], fmt(s["first_review_misses"]), fmt(s["first_false_positives"]),
                fmt(s["first_uncached_input_tokens"])) for s in breakdown if s["dimension"] == "all" and s["planned"]))
        if study == "main" and "demand" in modes:
            lines.extend(["", "## 按需加载（有回执的首答）", ""])
            table(lines, ["组", "级别", "通过/回执", "返工", "入口字节", "预载字节", "实读", "漏页", "首答 Token"],
                  ((arm, level, fraction(s["first"], len(sub)), s["retry"], s["entry_bytes"], s["preload_bytes"],
                    s["read"], s["omitted_pages"], fmt(s["first_tokens"]))
                   for arm in "BC" for level in ("L0", "L1", "L2", "L3")
                   if (sub := [r for r in rows if r["arm"] == arm and r["level"] == level and r["first_sent"]])
                   for s in [metrics(sub, cfg["retry"])]))
        repeated = list(variability(rows))
        lines.extend(["", "## 同材料波动", "", f"同型号、题目和组别下有 {len(repeated)} 组重复输入，"
                      f"其中 {sum(g[-1] for g in repeated)} 组首答结果不一致。"])
        table(lines, ["型号", "题目", "组", "首答数", "通过数"], (g[:-1] for g in repeated if g[-1]))
    lines.extend(["", "## 失分和异常", ""])
    table(lines, ["型号", "题目", "轮", "加载/组", "首答", "返工原因", "末答"],
          ((r["model"], r["task"], r["repeat"], r["mode"] + "/" + r["arm"],
            r["host_error"] or r["first_issue"] or (r["first_failures"] if r["first_status"] == "ok" else r["first_status"]),
            r["retry_reason"] or "—", "通过" if r["complete"] else r["retry_error"] or r["issue"] or
            (r["last_failures"] if r["status"] == "ok" else r["status"]))
           for r in rows if not r["first"] or not r["complete"]))
    lines.extend(["", f"封存摘要 `{root}`", ""])
    for filename, data in (("summary", rows), ("totals", totals), ("breakdown", breakdown), ("comparison", pairs)):
        write_csv(out / (filename + ".csv"), data)
    (out / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
