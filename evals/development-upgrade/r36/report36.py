"""Bounded evidence, per-round counters, and three-way stability on the original score."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import bootstrap36
import campaign36
from paper import encode
from report31 import csv_text
import report33
import report34
import report35
import stability36

ARCHIVE = "R36-Analysis.zip"
WITNESSES = report33.COLUMNS + ("change expected_witness actual_witness out_of_range matches_expected "
                                "first_reported reported_first_output matches_reported_first").split()
NOTATION = {"literal3": "原样", "escaped3": "转义"}


def _diagnosis(row):
    item = report35._diagnosis(row)
    for c in item["changes"]:
        # Use the original comparison. A hidden out-of-range integer and a real null export alike.
        c["matches_expected"] = f'hidden.evidence.{c["change"]}' not in item["failures"]
    return item


def summarize(scores):
    result = report35.summarize(scores)
    changes = [c for r in scores for c in r.get("diagnostics", {}).get("changes", [])]
    result.update(witness_accuracy=dict(n=sum(c["matches_expected"] for c in changes), d=len(changes)),
                  consistent_wrong=sum(c["matches_reported_first"] and not c["matches_expected"] for c in changes))
    for key in ("usage_input", "usage_cached", "usage_output", "usage_reasoning"):
        values = [r[key] for r in scores if r.get(key) is not None]
        result[key] = dict(total=sum(values) if values else None, measured=len(values))
    return result


def _scores(rows, diagnoses):
    for r, d in zip(rows, diagnoses, strict=True):
        full = None if r["complete"] is None else int(r["complete"] and d["trace_correct"] is True)
        yield dict(r, trace_status=d["trace_status"], trace_correct=d["trace_correct"], full_pass=full,
                   diagnostics=dict(r.get("diagnostics", {}), changes=d["changes"]))


def _notation_pairs(diagnoses):
    # Only compare opposite notations for the same menu and round.
    for n in range(1, campaign36.REPEATS + 1):
        index = {(d["cell"], d["task"]): d for d in diagnoses if d["repeat"] == n and d["status"] == "ok"}
        for cell in campaign36.CELLS:
            left, right = (index.get((cell, task)) for task in campaign36.TASKS)
            if left and right:
                yield dict(repeat=n, cell=cell, left=left["task"], right=right["task"],
                           left_ordinal=left["ordinal"], right_ordinal=right["ordinal"],
                           left_correct=left["before"][0]["correct"], right_correct=right["before"][0]["correct"],
                           before_delta=right["before"][0]["correct"] - left["before"][0]["correct"],
                           left_pass=left["complete"], right_pass=right["complete"],
                           pass_delta=right["complete"] - left["complete"],
                           warning=int("warning" in (left["transport"], right["transport"])))


def _series(values):
    return " / ".join(str(v) if v is not None else "—" for v in values)


def _stability_table(groups):
    lines = ["## 同输入三次作答", "",
             "三列结果按轮次排列，数字为卷号。只有三份主卷均格式合规才判定稳定性。"
             "严格口径另排除传输告警。输入和缓存用量来自客户端回执，不能证明服务端上下文完全相同。", "",
             "|材料|写法|前|中|后|主卷|严格|输入 Token|缓存 Token|耗时（秒）|",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for g in groups:
        marks = {None: "—", 0: "错", 1: "对"}
        trials = [f"{n} {marks[p]}" for n, p in zip(g["ordinals"], g["passes"], strict=True)]
        cells = [report33.LABELS[g["cell"]], NOTATION[g["task"]], *trials, stability36.LABELS[g["outcome"]],
                 stability36.LABELS[g["strict_outcome"]], _series(g["usage_input"]), _series(g["usage_cached"]),
                 _series([round(t / 1e9, 3) if t is not None else None for t in g["elapsed_ns"]])]
        lines.append("|" + "|".join(cells) + "|")
    return lines


def _summary_table(meta):
    lines = ["## 分轮、材料与写法", "",
             "|分组|主卷|全对|原版输出|单开值|回归识别|误报|首证正确|首证自洽|Token|耗时中位秒|",
             "|---|" + "---:|" * 10]
    groups = [(f"第 {k} 轮", v) for k, v in meta["rounds"].items()]
    groups += [(report33.LABELS[k], v) for k, v in meta["groups"].items()]
    groups += [(NOTATION[k], v) for k, v in meta["notation"].items()]
    for label, s in groups + [("合计", meta["overall"]), ("严格", meta["strict"])]:
        metrics = s["metrics"]
        fractions = [s["before"], s["singles"], metrics["regression_recall"], metrics["false_positive_rate"],
                     s["witness_accuracy"], s["witness_consistency"]]
        values = [label, f'{s["passed"]}/{s["scored"]}', f'{s["full_pass"]}/{s["scored"]}',
                  *map(report34._ratio, fractions), str(s["tokens"]) if s["measured"] else "—",
                  str(s["median_seconds"]) if s["median_seconds"] is not None else "—"]
        lines.append("|" + "|".join(values) + "|")
    return lines


def describe(meta, groups, diagnoses, pairs, factors):
    s, counts = meta["overall"], meta["stability"]
    lines = ["# R36 三轮稳定性复核", "",
             f'{meta["model"]} · {meta["version"]} · low。已签发 {s["issued"]}/24，未签发 {meta["unissued"]}。'
             f'主卷通过 {s["passed"]}/{s["scored"]}，含 18 个单开值全对 {s["full_pass"]} 份。'
             f'传输告警 {s["warnings"]}，宿主错误 {s["errors"]}，无回执 {s["unknown"]}，格式无效 {s["invalid"]}。', "",
             "八种输入中，" + "，".join(f"{label} {counts[key]}" for key, label in stability36.LABELS.items()) + "。"
             "每份独立计分，不用多数票替换错卷。格式无效的回执计入主卷失败，稳定性另列数据不足。", "",
             *_stability_table(groups), "", *_summary_table(meta), "",
             f'首证与标准答案相符 {report34._ratio(s["witness_accuracy"])}，'
             f'与自报首个样本相符 {report34._ratio(s["witness_consistency"])}。'
             f'其中 {s["consistent_wrong"]} 项自洽却答错。两项均按七个变更判定，包含无命中时应填的 null。', "",
             f'漏报 {s["misses"]} 项，涉及 {s["affected_samples"]} 个卷内样本。'
             f'其中关联漏报 {s["linked_misses"]} 项，涉及 {s["linked_samples"]} 个卷内样本。'
             f'用量覆盖 {s["measured"]} 份，输入用量中包含缓存部分。', "",
             "## 同轮对照", "", "以下均按主卷比较，右侧相对左侧。各对照复用答卷，不能视为独立重复。", "",
             "|左侧|右侧|胜|平|负|", "|---|---|---:|---:|---:|"]
    for left, right in report33.CONTRASTS:
        if left in campaign36.CELLS and right in campaign36.CELLS:
            delta = [p["pass_delta"] for p in pairs if p["left"] == left and p["right"] == right]
            lines.append(f"|{report33.LABELS[left]}|{report33.LABELS[right]}|"
                         f"{delta.count(1)}|{delta.count(0)}|{delta.count(-1)}|")
    delta = [f["pass_delta"] for f in factors]
    lines.extend([f"|原样|转义|{delta.count(1)}|{delta.count(0)}|{delta.count(-1)}|", "",
                  "材料对照按主卷可评分口径，写法对照要求两份均格式合规。"
                  "严格对照见 strict-pairs.csv 和 strict-factors.csv。", "",
                  *report35._loss_table(diagnoses), "",
                  "逐卷首证见 witnesses.csv，三轮状态与完整用量见 stability.csv。只分享 R36-Analysis.zip。"])
    return "\n".join(lines) + "\n"


def _csv(records, fields):
    return csv_text(report33._csv_rows(records, fields), fields)


def export(session, rows, events, pause):
    diagnoses = [_diagnosis(row) for row in rows]
    scores = list(_scores(rows, diagnoses))
    groups, repeats = stability36.compare(session.trials, scores, diagnoses)
    pairs, _ = report33.compare(scores)
    factors = list(_notation_pairs(diagnoses))
    meta = dict(session.header, planned=campaign36.COUNT, unissued=campaign36.COUNT - len(rows), pause=pause,
                overall=summarize(scores), strict=summarize([r for r in scores if r["transport"] == "ok"]),
                groups={c: summarize([r for r in scores if r["cell"] == c]) for c in campaign36.CELLS},
                rounds={str(n): summarize([r for r in scores if r["repeat"] == n]) for n in range(1, 4)},
                notation={t: summarize([r for r in scores if r["task"] == t]) for t in campaign36.TASKS},
                stability=stability36.counts(groups), strict_stability=stability36.counts(groups, "strict_outcome"),
                full_stability=stability36.counts(groups, "full_outcome"),
                pairs=len(pairs), repeats=len(repeats), factor_pairs=len(factors))
    trials = [dict(t.row, metrics=r.get("metrics", {})) for t, r in zip(session.trials, rows)]
    files = {
        "REPORT.md": describe(meta, groups, diagnoses, pairs, factors), "status.json": encode(meta),
        "R36-Diff.json": encode(dict(revision=meta["revision"], plan=meta["plan"], rows=diagnoses)),
        "events.json": encode(events), "trials.json": encode(trials),
        "scores.csv": _csv(scores, report34.SCORES),
        "samples.csv": _csv((dict(r, **s) for r in rows for s in r.get("details", [])), report33.DETAILS),
        "costs.csv": _csv(report33._costs(scores), report33.COSTS),
        "stability.csv": _csv(groups, stability36.STABILITY),
    }
    for name, key, columns in (("before", "before", report35.BEFORE), ("losses", "loss_groups", report35.LOSSES),
                               ("singles", "singles", report34.TRACE), ("witnesses", "changes", WITNESSES)):
        files[name + ".csv"] = _csv((dict(d, **item) for d in diagnoses for item in d[key]), columns)
    factor_fields = ("repeat cell left right left_ordinal right_ordinal left_correct right_correct before_delta "
                     "left_pass right_pass pass_delta warning").split()
    for name, records, fields in (("pairs", pairs, report33.PAIRS), ("repeats", repeats, stability36.REPEATS),
                                  ("factors", factors, factor_fields)):
        files[name + ".csv"] = _csv(records, fields)
        files["strict-" + name + ".csv"] = _csv((p for p in records if not p["warning"]), fields)
    with TemporaryDirectory(dir=session.folder) as tmp:
        path = Path(tmp) / ARCHIVE
        with ZipFile(path, "w", ZIP_DEFLATED) as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        path.replace(session.folder / ARCHIVE)
    return meta
