"""Show both attribution rules, with model and experiment kept separate."""
from collections import defaultdict

import materials30 as m
from paper import decode
from preflight29 import _development, _tools
from report23 import fmt, group_by, table, triple
from report24 import fraction
from report26 import differences
from report29 import error_changes, observations, usage
from scoring import write_csv


def comparable(rows, cfg, status):
    blocks = defaultdict(list)
    required = set(m.cells(cfg))
    for row in rows:
        blocks[triple(row)].append(row)
    for block in blocks.values():
        if len(block) != len(required) or {(r["mode"], r["arm"]) for r in block} != required:
            raise ValueError("incomplete schedule")
        if all(r[status] not in ("error", "missing") for r in block):
            yield from block


def comparisons(groups, cfg):
    for mode, arm in groups:
        target = "N" if cfg["study"] == "probe" else "C"
        if arm != target and (mode, target) in groups:
            yield (mode, arm), (mode, target)
        if mode == "fixed" and ("demand", arm) in groups:
            yield (mode, arm), ("demand", arm)
    if cfg["stage"] == "pilot":
        yield ("demand", "A"), ("fixed", "C")
    if cfg["stage"] == "format":
        yield ("fixed", "A"), ("fixed", "B")


def _stats(rows, cfg):
    summary = observations(rows, cfg["retry"])
    for key in ("protocol_error", "scope_missing", "scope_extra", "scope_redundant",
                "unlimited_pass", "retry_unissued"):
        values = [r[key] for r in rows if r[key] is not None]
        summary[key + "_n"] = len(values)
        summary[key] = sum(values) if values else None
    summary["recovered_tasks"] = len({r["task"] for r in rows if r["recovered"]})
    summary["extended_pass"] = sum(r["complete"] and r["unlimited_pass"] != 0 for r in rows)
    confirmed = [r for r in rows if r["read_state"] == "read" and (
        cfg["stage"] != "transfer" or "handoff" in decode(r["pages"]))]
    summary["contract_read"] = len(confirmed) if cfg["stage"] == "transfer" and any(
        r["mode"] == "demand" for r in rows) else None
    summary["read_complete"] = sum(r["complete"] for r in confirmed) if any(r["tool_offered"] for r in rows) else None
    return summary


def _measures(rows, cfg, rule, models, pairs):
    selected = list(comparable(rows, cfg, rule))
    for model in cfg["models"]:
        tags = dict(stage=cfg["stage"], model=model, rule=rule)
        groups = {cell: [] for cell in m.cells(cfg)}
        for r in selected:
            if r["model"] == model:
                groups[r["mode"], r["arm"]].append(r)
        for (mode, arm), group in groups.items():
            models.append(dict(tags, mode=mode, arm=arm, **_stats(group, cfg)))
        for left, right in comparisons(groups, cfg):
            a, b = groups[left], groups[right]
            before, after = ({triple(r): r for r in group} for group in (a, b))
            same = sum(before[k]["input_sha256"] == after[k]["input_sha256"] for k in before)
            scope = {}
            for metric in ("scope_missing", "scope_extra", "scope_redundant"):
                joint = [k for k in before if None not in (before[k][metric], after[k][metric])]
                scope[metric + "_pairs"] = len(joint)
                for label, side in (("left", before), ("right", after)):
                    scope[label + "_" + metric] = sum(side[k][metric] > 0 for k in joint) if joint else None
            pairs.append(dict(tags, **scope, left="-".join(left), right="-".join(right),
                              removed=m.base.REMOVED.get(left[1], "") if right[1] == "C" else "", same_inputs=same,
                              **differences(a, b), **error_changes(before, after, before.keys())))


def report(out, batches):
    models, pairs, scores, preflight = [], [], [], []
    lines = ["# R30 盲测", "", "A 公共题面，B、V、W 依次为 R27、R28、R29，C 为当前版本。"
             "移除实验 D、R、T 依次移除交付、审查、协作材料，每组与同题 C 配对。"
             "读页 P 指定、N 自主。format 单独比较 A 原格式、B 简明提示、C 原格式加结构约束。", "",
             "协议错误计失败。缺卷或宿主错误排除全组配对。CSV 的 legacy_status 行另列旧排除规则。"
             "通过按原行为检查，扩展通过另要求无限额边界正确。工具补读的正确交付单独统计。", "",
             *usage(out, batches)]
    for stage, (plan, rows, root) in batches.items():
        cfg = plan["config"]
        scores.extend(dict(row, stage=stage) for row in rows)
        if stage == "check":
            tools = batches["tools"][1] if "tools" in batches else []
            for model, tests in group_by(rows, "model").items():
                preflight.append(dict(model=model, **_development(tests),
                                      **_tools([r for r in tools if r["model"] == model])))
        start = len(models)
        _measures(rows, cfg, "status", models, pairs)
        lines.extend(["", f"## {stage}", "", f"记录根 `{root}`。", ""])
        table(lines, ["型号", "加载/组", "首答", "最终", "扩展通过", "首答合规", "协议错", "读到契约", "补读且通过", "返工", "挽回题数", "Token"],
              ((s["model"], s["mode"] + "/" + s["arm"], fraction(s["first"], s["planned"]),
                fraction(s["complete"], s["planned"]), fmt(s["extended_pass"]),
                fraction(s["first_dev_ok"], s["planned"]), fmt(s["protocol_error"]),
                fmt(s["contract_read"]), fmt(s["read_complete"]), s["retry"], s["recovered_tasks"], fmt(s["tokens"])) for s in models[start:]))
        _measures(rows, cfg, "legacy_status", models, pairs)
        write_csv(out / stage / "summary.csv", rows)
    for name, data in (("models", models), ("pairs", pairs), ("scores", scores), ("preflight", preflight)):
        if data:
            write_csv(out / (name + ".csv"), data)
    (out / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Report:", out / "REPORT.md")
    return int(any(r["status"] != "ok" or (r["arm"] == "P" and not r["complete"]) for r in scores))
