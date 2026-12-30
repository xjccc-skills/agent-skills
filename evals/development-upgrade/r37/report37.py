"""Behavior-based scores and paired costs for the issued portion of one batch."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import campaign37 as campaign
from paper import encode
from report31 import csv_text
import report33

ARCHIVE = "R37-Analysis.zip"
KINDS = ("public", "fix", "guard")
SCORES = report33.COLUMNS + ("mode level entries pages starter_sha256 body_sha256 input_sha256 "
                             "transport reason status complete ready false_ready failures "
                             "public_failed fix_failed guard_failed").split()
CHECKS = report33.COLUMNS + ["name", "kind", "passed"]


def _annotate(row):
    if row["status"] == "ok":
        checks = row["checks"]
        counts = {kind + "_failed": sum(not c["passed"] for c in checks if c["kind"] == kind)
                  for kind in KINDS}
    else:
        counts = {}
    return dict(row, **counts, false_ready=int(row.get("ready") is True and row["complete"] == 0))


def _compare(rows):
    pairs, repeats = report33.compare(rows)
    # Also compare all three guides directly with the unassisted prompt, within round.
    bare = {(r["task"], r["repeat"]): r for r in rows if r["cell"] == "bare" and r["complete"] is not None}
    for r in rows:
        left = bare.get((r["task"], r["repeat"]))
        if left and r["cell"] == "all_demand" and r["complete"] is not None:
            pairs.append(report33._pair(left, r))
    return pairs, repeats


def summarize(rows, expected_pairs):
    result = report33.summarize(rows)
    del result["metrics"]  # Numerical evidence metrics from R33 do not apply to patches.
    valid = [r for r in rows if r["status"] == "ok"]
    passed = result["passed"]
    measured = result["measured"] == len(rows)
    regressions = sum(r["guard_failed"] > 0 for r in valid)
    _, repeats = report33.compare(rows)
    both = sum(p["left_pass"] and p["right_pass"] for p in repeats)
    mixed = sum(p["pass_delta"] != 0 for p in repeats)
    stability = dict(both_pass=both, mixed=mixed, both_fail=len(repeats) - both - mixed,
                     incomplete=expected_pairs - len(repeats))
    result.update(valid=len(valid), regressions=regressions, stability=stability,
                  success_rate=dict(n=passed, d=result["scored"]),
                  regression_rate=dict(n=regressions, d=len(valid)),
                  stable_success_rate=dict(n=both, d=len(repeats)),
                  public_passed=sum(r["public_failed"] == 0 for r in valid),
                  fix_passed=sum(r["fix_failed"] == 0 for r in valid),
                  false_ready=sum(r["false_ready"] for r in rows),
                  declared_ready=sum(r.get("ready") is True for r in rows),
                  tokens_per_success=round(result["tokens"] / passed, 2) if passed and measured else None)
    return result


def _groups(rows, name, keys, expected_pairs):
    return {key: summarize([r for r in rows if r[name] == key], expected_pairs) for key in keys}


def describe(meta, rows):
    s = meta["overall"]
    lines = ["# R37 工程修复盲测", "",
             f'{meta["model"]} · {meta["version"]} · {meta["effort"]}。已签发 {s["issued"]}/{meta["planned"]}，'
             f'宿主错误 {s["errors"]}，无回执 {s["unknown"]}，未签发 {meta["unissued"]}。'
             f'可评分 {s["scored"]}，其中格式无效 {s["invalid"]}，传输告警 {s["warnings"]}。', "",
             "|材料|修复成功 / 可评分|新增回归 / 可运行|两轮都成功 / 完整配对|每次成功用 Token|",
             "|---|---:|---:|---:|---:|"]
    for key, scope in [*meta["groups"].items(), ("合计", s)]:
        ratios = [report33._ratio(scope[k]) for k in ("success_rate", "regression_rate", "stable_success_rate")]
        cost = scope["tokens_per_success"]
        lines.append(f'|{report33.LABELS.get(key, key)}|' + "|".join(ratios) + f'|{cost if cost is not None else "—"}|')
    counts = s["stability"]
    lines.extend(["", f'同输入两轮都通过 {counts["both_pass"]} 组，结果变化 {counts["mixed"]} 组，'
                  f'两轮都失败 {counts["both_fail"]} 组，数据不足 {counts["incomplete"]} 组。'
                  f'自报就绪 {s["declared_ready"]} 份，其中错误就绪 {s["false_ready"]} 份。',
                  "", f'已签发用量覆盖 {s["measured"]}/{s["issued"]}。每次成功成本包含已计量失败的消耗，'
                  '缺少任一用量或零成功时留空。未收齐的批次只展示当前观察。', "",
                  "成功要求公开样例、隐藏修复和正常行为保护全部通过。格式无效计修复失败，不判断其回归。"
                  "漏收及宿主错误不计答卷。严格口径剔除传输告警，详见 status.json。", "",
                  "每题每组只有两次独立首答。材料内容和长度同时变化，不能单独归因于某条规则。", "",
                  "## 需复核的卷", ""])
    for row in rows:
        if row["complete"] != 1:
            why = "、".join(row.get("failures", [])) or row.get("reason") or row["status"]
            lines.append(f'- 第 {row["ordinal"]} 卷，{row["task"]}，{report33.LABELS[row["cell"]]}，{why}。')
    if s["passed"] == s["issued"]:
        lines.append("已签发记录中暂无失败或缺失。")
    return "\n".join(lines) + "\n"


def export(session, rows, events, pause, calibration):
    rows = [_annotate(r) for r in rows]
    strict = [r for r in rows if r["transport"] == "ok"]
    pairs, repeats = _compare(rows)
    tasks, cells = campaign.TASKS, campaign.CELLS
    expected = len(tasks) * len(cells)
    meta = dict(session.header, planned=campaign.COUNT, unissued=campaign.COUNT - len(rows), pause=pause,
                overall=summarize(rows, expected), strict=summarize(strict, expected),
                groups=_groups(rows, "cell", cells, len(tasks)),
                strict_groups=_groups(strict, "cell", cells, len(tasks)),
                tasks=_groups(rows, "task", tasks, len(cells)),
                pairs=len(pairs), repeats=len(repeats))
    checks = [{**{k: r[k] for k in report33.COLUMNS}, **check} for r in rows for check in r.get("checks", [])]
    files = {
        "REPORT.md": describe(meta, rows), "status.json": encode(meta),
        "events.json": encode(events), "calibration.json": encode(calibration),
        "R37-Diff.json": encode(dict(plan=session.header["plan"], rows=rows)),
        "repairs.csv": csv_text(report33._csv_rows(rows, SCORES), SCORES),
        "checks.csv": csv_text(checks, CHECKS),
        "costs.csv": csv_text(report33._costs(rows), report33.COSTS),
    }
    for name, items in (("pairs", pairs), ("repeats", repeats)):
        files[name + ".csv"] = csv_text(items, report33.PAIRS)
        files["strict-" + name + ".csv"] = csv_text((p for p in items if not p["warning"]), report33.PAIRS)
    output = session.folder / ARCHIVE
    with TemporaryDirectory(dir=session.folder) as temp:
        path = Path(temp) / output.name
        with ZipFile(path, "w", ZIP_DEFLATED) as archive:
            for name, text in files.items():
                archive.writestr(name, text)
        path.replace(output)
    return meta
