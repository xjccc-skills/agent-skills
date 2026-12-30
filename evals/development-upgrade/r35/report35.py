"""Export only bounded observations and comparisons within this R35 batch."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import bootstrap35
import campaign35 as campaign
import evidence34
from paper import encode
from report31 import csv_text
import report33
import report34

ARCHIVE = "R35-Analysis.zip"
BEFORE = report33.COLUMNS + "sample before spec actual out_of_range correct history_expected history_reported".split()
LOSSES = report33.COLUMNS + ["sample", "kind", "missed_changes"]
FACTORS = ("factor cell left right left_ordinal right_ordinal left_expected right_expected "
           "left_actual right_actual left_out_of_range right_out_of_range left_correct right_correct "
           "before_delta left_pass right_pass pass_delta warning").split()
CONTRASTS = (
    ("count", "literal2", "literal3", "原样空格，2 段 → 3 段"),
    ("count", "escaped2", "escaped3", "显式转义，2 段 → 3 段"),
    ("notation", "literal2", "escaped2", "2 段，原样 → 转义"),
    ("notation", "literal3", "escaped3", "3 段，原样 → 转义"),
)


def _diagnosis(row):
    identity = {key: row[key] for key in report33.COLUMNS}
    diag = row.get("diagnostics", {})
    singles = diag.get("singles", [])
    changes = deepcopy(diag.get("changes", []))
    by_key = {(x["change"], x["sample"]): x for x in singles}
    tail = [by_key[(1, i)] for i in evidence34.pair("transfer34")] if singles else []
    for change in changes:
        for sample in change["extra_samples"] + change["missed_samples"]:
            single = by_key.get((change["change"], sample["sample"]))
            sample["single_correct"] = single["correct"] if single else None
    return dict(identity, transport=row["transport"], status=row["status"], complete=row["complete"],
                before_error_samples=diag.get("before_error_samples", []),
                history_error_samples=diag.get("history_error_samples", []),
                history_invalid_order=diag.get("history_invalid_order"),
                failures=row.get("failures", []), trace_status=diag.get("status", "unavailable"),
                trace_correct=diag.get("correct"), singles=singles, changes=changes,
                before=diag.get("before", []), loss_groups=diag.get("loss_groups", []),
                tail_pair_x=tail, candidate_errors=[s for s in row.get("details", []) if not s["correct"]])


def summarize(rows):
    result = report34.summarize(rows)
    diagnostics = [row["diagnostics"] for row in rows if row["status"] == "ok"]
    before = [sample for d in diagnostics for sample in d["before"]]
    losses = [g for d in diagnostics for g in d["loss_groups"]]
    linked = [g for g in losses if g["kind"] == "linked"]
    recall = result["metrics"]["regression_recall"]
    misses = sum(len(g["missed_changes"]) for g in losses)
    if misses != recall["d"] - recall["n"]:
        raise ValueError("逐样本漏报与主卷回归识别数不一致")
    result.update(before=dict(n=sum(s["correct"] for s in before), d=len(before)),
                  first_before=dict(n=sum(d["before"][0]["correct"] for d in diagnostics), d=len(diagnostics)),
                  misses=misses, affected_samples=len(losses), linked_samples=len(linked),
                  linked_misses=sum(len(g["missed_changes"]) for g in linked))
    return result


def factor_pairs(diagnoses):
    """Compare sample one within each menu and omit the unbalanced second pass."""
    index = {(d["cell"], d["task"]): d for d in diagnoses if d["repeat"] == 1 and d["status"] == "ok"}
    for kind, left, right, _ in CONTRASTS:
        for cell in campaign.CELLS:
            a, b = index.get((cell, left)), index.get((cell, right))
            if not a or not b:
                continue
            result = dict(factor=kind, cell=cell, left=left, right=right,
                          pass_delta=b["complete"] - a["complete"],
                          warning=int("warning" in (a["transport"], b["transport"])))
            for side, row in (("left", a), ("right", b)):
                first = row["before"][0]
                result[side + "_ordinal"] = row["ordinal"]
                result[side + "_pass"] = row["complete"]
                result[side + "_expected"] = first["before"]
                for key in ("actual", "out_of_range", "correct"):
                    result[side + "_" + key] = first[key]
            result["before_delta"] = int(result["right_correct"]) - int(result["left_correct"])
            yield result


def _factor_table(factors):
    lines = ["## 首轮单因素对照", "",
             "同一组材料和样本位置，只改变第一个样本的一个因素。胜负按右侧相对左侧的原版输出正确性计算。"
             "只纳入两边均格式合规的首答，第二次作答不进入本表。", "",
             "|对照|配对数|右胜|同对|同错|左胜|主卷净增通过|", "|---|---:|---:|---:|---:|---:|---:|"]
    for _, left, right, label in CONTRASTS:
        rows = [p for p in factors if (p["left"], p["right"]) == (left, right)]
        delta = [p["before_delta"] for p in rows]
        both = sum(p["left_correct"] and p["right_correct"] for p in rows)
        net = sum(p["pass_delta"] for p in rows) if rows else "—"
        lines.append(f"|{label}|{len(rows)}/4|{delta.count(1)}|{both}|{delta.count(0) - both}|{delta.count(-1)}|{net}|")
    return lines


def _loss_table(diagnoses):
    lines = ["## 原版错值与关联漏报", "",
             "同卷同样本的所有漏报列为一组。仅当原版算错、历史列表规范且把原本通过的样本标成旧错、"
             "七种变更均未勾选该样本时，标为关联。关联只能说明记录彼此相容，无法确定模型内部原因。", "",
             "|卷|题|样本|原版应得|实填|报为旧错|漏报变更|分类|", "|---:|---|---:|---:|---:|---|---|---|"]
    details = []
    for d in diagnoses:
        losses = {g["sample"]: g for g in d["loss_groups"]}
        for sample in d["before"]:
            n = sample["sample"]
            group = losses.get(n)
            if sample["correct"] and not group and sample["history_expected"] == sample["history_reported"]:
                continue
            kind = {"linked": "关联", "other": "其他"}[group["kind"]] if group else "无漏报"
            actual = "越界" if sample["out_of_range"] else sample["actual"]
            missed = "、".join(map(str, group["missed_changes"])) if group else "—"
            details.append(f'|{d["ordinal"]}|{d["task"]}|{n}|{sample["before"]}|{actual}|'
                           f'{"是" if sample["history_reported"] else "否"}|{missed}|{kind}|')
    return lines + (details or ["|—|可核对样本无上述差异|—|—|—|—|—|—|"])


def describe(meta, diagnoses, pairs, repeats, factors):
    s = meta["overall"]
    lines = ["# R35 连续空白段与显式转义盲测", "",
             f'{meta["model"]} · {meta["version"]} · low。已签发 {s["issued"]}/24，'
             f'可评分 {s["scored"]}，主卷通过 {s["passed"]}，含单开输出全对 {s["full_pass"]}。'
             f'传输告警 {s["warnings"]}，宿主错误 {s["errors"]}，无回执 {s["unknown"]}，格式无效 {s["invalid"]}。', "",
             f'有效单开记录 {s["trace_scored"]} 份。终态用量覆盖 {s["measured"]} 份，'
             f'合计 {s["tokens"] if s["measured"] else "—"} Token。', "",
             f'漏报共 {s["misses"]} 项，涉及 {s["affected_samples"]} 个卷内样本。'
             f'其中 {s["linked_samples"]} 个样本符合关联条件，涉及 {s["linked_misses"]} 项漏报。'
             '所有漏报仍计入主卷。', "",
             "|材料|主卷|全对|原版输出|单开值|误报|回归识别|首个证据与自报相符|关联漏报项|Token|",
             "|---|" + "---:|" * 9]
    for label, group in [*((report33.LABELS[k], v) for k, v in meta["groups"].items()), ("合计", s)]:
        metrics = group["metrics"]
        lines.append(f'|{label}|{group["passed"]}/{group["scored"]}|{group["full_pass"]}/{group["scored"]}|'
                     f'{report34._ratio(group["before"])}|{report34._ratio(group["singles"])}|{report34._ratio(metrics["false_positive_rate"])}|'
                     f'{report34._ratio(metrics["regression_recall"])}|{report34._ratio(group["witness_consistency"])}|'
                     f'{group["linked_misses"]}|{group["tokens"] if group["measured"] else "—"}|')
    lines += ["", *_factor_table(factors), "", *_loss_table(diagnoses)]
    lines.extend(_comparisons(pairs, repeats))
    lines += ["", "全对要求主卷和 18 个单开值全部正确。材料统计含重复卷，配对会复用答卷。"
              "逐项明细见 R35-Diff.json。严格口径排除传输告警。"]
    return "\n".join(lines) + "\n"


def _comparisons(pairs, repeats):
    lines = ["", "## 同题同轮的材料对照", "",
              "右侧相对左侧。胜负按主卷计算，排除未回收与宿主错误。严格配对另见 strict-pairs.csv。", "",
              "|左侧|右侧|胜|平|负|净增通过|", "|---|---|---:|---:|---:|---:|"]
    for left, right in report33.CONTRASTS:
        if left in campaign.CELLS and right in campaign.CELLS:
            delta = [p["pass_delta"] for p in pairs if p["left"] == left and p["right"] == right]
            lines.append(f"|{report33.LABELS[left]}|{report33.LABELS[right]}|{delta.count(1)}|{delta.count(0)}|"
                         f"{delta.count(-1)}|{sum(delta) if delta else '—'}|")
    located = [p for p in repeats if p["same_error_locations"] is not None]
    lines += ["", f'三空白段的同输入两轮可比较 {len(repeats)}/8 对，主卷通过状态变化 '
              f'{sum(p["pass_delta"] != 0 for p in repeats)} 对，主卷失败项变化 '
              f'{sum(not p["same_failures"] for p in repeats)} 对。可定位 {len(located)} 对，错误位置或状态变化 '
              f'{sum(not p["same_error_locations"] for p in located)} 对。']
    return lines


def export(session, rows, events, pause):
    diagnoses = [_diagnosis(row) for row in rows]
    scores = [dict(r, trace_status=d["trace_status"], trace_correct=d["trace_correct"],
                   full_pass=None if r["complete"] is None else int(r["complete"] and d["trace_correct"] is True))
              for r, d in zip(rows, diagnoses, strict=True)]
    pairs, repeats = report33.compare(scores)
    report34._stability(repeats, diagnoses)
    factors = list(factor_pairs(diagnoses))
    groups = {cell: summarize([r for r in scores if r["cell"] == cell]) for cell in campaign.CELLS}
    meta = dict(session.header, planned=campaign.COUNT, unissued=campaign.COUNT - len(rows), pause=pause,
                overall=summarize(scores), strict=summarize([r for r in scores if r["transport"] == "ok"]),
                groups=groups, pairs=len(pairs), repeats=len(repeats), factor_pairs=len(factors),
                primary=summarize([r for r in scores if r["repeat"] == 1]))
    trials = [dict(t.row, metrics=r.get("metrics", {})) for t, r in zip(session.trials, rows)]
    details = [dict(r, **s) for r in scores for s in r.get("details", [])]
    singles = [dict(d, **s) for d in diagnoses for s in d["singles"]]
    before = [dict(d, **s) for d in diagnoses for s in d["before"]]
    losses = [dict(d, **g) for d in diagnoses for g in d["loss_groups"]]
    files = {
        "before.csv": csv_text(before, BEFORE),
        "losses.csv": csv_text(report33._csv_rows(losses, LOSSES), LOSSES),
        "factors.csv": csv_text(factors, FACTORS),
        "strict-factors.csv": csv_text((p for p in factors if not p["warning"]), FACTORS),
        "REPORT.md": describe(meta, diagnoses, pairs, repeats, factors), "status.json": encode(meta),
        "R35-Diff.json": encode(dict(revision=meta["revision"], plan=meta["plan"], rows=diagnoses)),
        "events.json": encode(events), "trials.json": encode(trials),
        "scores.csv": csv_text(report33._csv_rows(scores, report34.SCORES), report34.SCORES),
        "samples.csv": csv_text(report33._csv_rows(details, report33.DETAILS), report33.DETAILS),
        "singles.csv": csv_text(singles, report34.TRACE),
        "costs.csv": csv_text(report33._costs(scores), report33.COSTS),
        "pairs.csv": csv_text(pairs, report33.PAIRS),
        "strict-pairs.csv": csv_text((p for p in pairs if not p["warning"]), report33.PAIRS),
        "repeats.csv": csv_text(repeats, report34.REPEATS),
    }
    output = session.folder / ARCHIVE
    with TemporaryDirectory(dir=session.folder) as tmp:
        path = Path(tmp) / ARCHIVE
        with ZipFile(path, "w", ZIP_DEFLATED) as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        path.replace(output)
    return meta
