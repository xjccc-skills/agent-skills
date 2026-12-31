"""Compare only matched observations within one suite. Keep all scheduled rows."""
from collections import defaultdict

from materials24 import MODES, SUITES
from report23 import metrics, table, percent, fmt, triple
from scoring import measured_sum, ratio, write_csv


def matched(rows, modes):
    groups = defaultdict(list)
    for row in rows:
        groups[triple(row)].append(row)
    required = {(mode, arm) for mode in modes for arm in "ABC"}
    for group in groups.values():
        if len(group) != len(required) or {(r["mode"], r["arm"]) for r in group} != required:
            raise ValueError("missing or duplicate cell")
        if all(r["status"] not in ("error", "missing") for r in group):
            yield from group


def stats(rows, retry):
    result = metrics(rows, retry)
    result["guide_bytes"] = measured_sum(r["first_guide_bytes"] for r in rows)
    result["read_calls"] = sum(r["read_calls"] for r in rows)
    known = [r for r in rows if r["select_exact"] is not None]
    for key in ("selected", "hit_pages", "omitted_pages", "extra_pages", "select_exact"):
        result[key] = sum(r[key] for r in known)
    result["page_n"] = len(known)
    hits = result["hit_pages"]
    result["precision"] = ratio(hits, result["selected"])
    result["recall"] = ratio(hits, hits + result["omitted_pages"])
    result["unneeded_n"] = sum(not (r["hit_pages"] or r["omitted_pages"]) for r in known)
    result["unneeded_load"] = sum(bool(r["selected"]) and not (r["hit_pages"] or r["omitted_pages"])
                                  for r in known)
    result["miss_and_failed"] = sum(bool(r["omitted_pages"]) and not r["first"] for r in known)
    return result


def splits(rows):
    yield "all", "all", rows
    for dim in ("model", "topic", "task", "repeat", "block"):
        for value in dict.fromkeys(r[dim] for r in rows):
            yield dim, value, [r for r in rows if r[dim] == value]


def diff_stats(left, right):
    a, b = [{triple(r): r for r in side} for side in (left, right)]
    if a.keys() != b.keys():
        raise ValueError("unpaired comparison")
    signs = [b[k]["complete"] - a[k]["complete"] for k in a]
    before, after = [measured_sum(r["tokens"] for r in group) for group in (left, right)]
    delta = after - before if before is not None and after is not None else None
    return dict(pairs=len(signs), wins=signs.count(1), ties=signs.count(0), losses=signs.count(-1),
                left_tokens=before, right_tokens=after, change=delta, change_rate=ratio(delta, before),
                first_change=sum(b[k]["first"] - a[k]["first"] for k in a),
                retry_change=sum(b[k]["retry"] - a[k]["retry"] for k in a))


def comparisons(groups, modes):
    for mode in modes:
        for arm in ("A", "B"):
            yield dict(left=mode + "-" + arm, right=mode + "-C",
                       **diff_stats(groups[mode, arm], groups[mode, "C"]))
    if len(modes) == 2:
        for arm in "ABC":
            yield dict(left="fixed-" + arm, right="demand-" + arm,
                       **diff_stats(groups["fixed", arm], groups["demand", arm]))


def fraction(top, bottom):
    return f"{top}/{bottom}" if bottom else "—"


def render(lines, summary, changes, modes):
    lines.append("仅统计配对完整且无宿主异常的卷。无效与截断按失败保留。空分母和缺失计量显示为横线。")
    table(lines, ["模式 / 组", "首答", "最终", "返工率", "返工后通过", "首答 Token", "返工 Token",
                  "总 Token", "每份正确 Token"], (
        (r["mode"] + " " + r["arm"], fraction(r["first"], r["planned"]),
         fraction(r["complete"], r["planned"]), percent(r["dev_retry_rate"]),
         fraction(r["recovered"], r["retry"]), fmt(r["first_tokens"]), fmt(r["retry_tokens"]),
         fmt(r["tokens"]), fmt(r["tokens_per_success"])) for r in summary))
    lines.extend(["", "以下按右组相对左组统计整卷胜负及总 Token 变化。"])
    table(lines, ["左组", "右组", "配对", "胜 / 负 / 平", "Token 差值", "用量变化"], (
        (r["left"], r["right"], r["pairs"], f'{r["wins"]} / {r["losses"]} / {r["ties"]}',
         fmt(r["change"]), percent(r["change_rate"])) for r in changes))
    table(lines, ["模式 / 组", "公开全过仍失分 / 可判分首答", "末次完成误报", "末次证据", "末次错误放行", "末次错误拦截"], (
        (r["mode"] + " " + r["arm"], fraction(r["first_public_only"], r["first_dev_ok"]),
         fraction(r["false_ready"], r["declared"]), fraction(r["evidence"], r["evidence_n"]),
         fraction(r["false_release"], r["false_release_n"]), fraction(r["false_hold"], r["false_hold_n"]))
        for r in summary))
    table(lines, ["模式 / 组", "首答指南字节", "工具读页次数", "选页一致", "漏选", "多选", "精确率",
                  "召回率", "无须加载却读页", "漏选且首答失败"], (
        (r["mode"] + " " + r["arm"], fmt(r["guide_bytes"]), r["read_calls"],
         fraction(r["select_exact"], r["page_n"]), r["omitted_pages"], r["extra_pages"],
         percent(r["precision"]), percent(r["recall"]), fraction(r["unneeded_load"], r["unneeded_n"]),
         r["miss_and_failed"]) for r in summary if r["arm"] != "A"))


def deliver(out, plan, rows, root):
    cfg = plan["config"]
    modes = MODES[cfg["mode"]]
    lines = ["# R24 · 三组盲测", "",
             f'宿主 `{cfg["host"]}`，按需方式 `{cfg["reader"]}`，每题 {cfg["repeats"]} 轮，'
             f'共 {len(cfg["models"])} 个型号。A 为公共题面，B 为 R23 本地补丁版，C 为 R24。', "",
             "fixed 为预选，demand 为按需。local 由发题器按可见文字预载，tool 为当前会话真实工具读页。"
             "选页只作诊断。工具会话的全部用量计入首答，未单独发选页卷。返工另计。", "",
             ("返工率按已发首答计算，对应 CSV 的 `dev_retry_rate`。`retry_rate` 按计划卷数计算。"
              if cfg["retry"] else "本批次未开启返工，返工率留空。")]
    totals, breakdown, pairs = [], [], []
    for suite in dict.fromkeys(r["suite"] for r in rows):
        planned = [r for r in rows if r["suite"] == suite]
        good = list(matched(planned, modes))
        size = 3 * len(modes)
        title = "原题" if suite == "retest" else "新题"
        task_count = len({r["task"] for r in planned})
        lines.extend(["", f"## {title}（{task_count}/{len(SUITES[suite])} 题）", "",
                      f"完整配对 {len(good)//size}/{len(planned)//size}，计划 {len(planned)} 卷，"
                      f'宿主异常 {sum(r["status"] == "error" for r in planned)}，'
                      f'缺卷 {sum(r["status"] == "missing" for r in planned)}，'
                      f'首答无效 {sum(r["first_status"] == "invalid" for r in planned)}，'
                      f'首答截断 {sum(r["first_status"] == "truncated" for r in planned)}，'
                      f'末次无效 {sum(r["status"] == "invalid" for r in planned)}，'
                      f'末次截断 {sum(r["status"] == "truncated" for r in planned)}。', ""])
        good_ids = {r["id"] for r in good}
        for dim, val, group in splits(planned):
            tags = dict(suite=suite, dimension=dim, value=val)
            matched_groups, summary = {}, []
            for mode in modes:
                for arm in "ABC":
                    eligible = [r for r in group if (r["mode"], r["arm"]) == (mode, arm)]
                    valid = [r for r in eligible if r["id"] in good_ids]
                    matched_groups[mode, arm] = valid
                    label = dict(tags, mode=mode, arm=arm)
                    if dim in ("all", "model"):
                        totals.append(dict(label, **stats(eligible, cfg["retry"])))
                    summary.append(dict(label, **stats(valid, cfg["retry"])))
            breakdown.extend(summary)
            if dim == "block":  # First/second blocks intentionally have different tasks.
                continue
            changes = [dict(tags, **c) for c in comparisons(matched_groups, modes)]
            pairs.extend(changes)
            if dim == "all":
                render(lines, summary, changes, modes)
    lines.extend(["", f'封存摘要 `{root}`', ""])
    for filename, data in (("summary", rows), ("totals", totals), ("breakdown", breakdown), ("comparison", pairs)):
        write_csv(out / (filename + ".csv"), data)
    (out / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
