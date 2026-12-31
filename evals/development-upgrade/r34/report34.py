"""Export only bounded observations and comparisons within this R34 batch."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import bootstrap34
import campaign34 as campaign
import evidence34
from paper import encode
from report31 import csv_text
import report33 as prior

ARCHIVE = "R34-Analysis.zip"
REPEATS = prior.PAIRS + ["same_failures", "same_error_locations", "same_trace_status"]
TRACE = prior.COLUMNS + ["change", "sample", "expected", "actual", "out_of_range", "correct"]
SCORES = prior.SCORES + ["trace_status", "trace_correct", "full_pass"]


def _diagnosis(row):
    identity = {key: row[key] for key in prior.COLUMNS}
    diag = row.get("diagnostics", {})
    singles = diag.get("singles", [])
    changes = deepcopy(diag.get("changes", []))
    by_key = {(x["change"], x["sample"]): x for x in singles}
    tail = [by_key[(1, i)] for i in evidence34.pair(row["task"])] if singles else []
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
                tail_pair_x=tail, candidate_errors=[s for s in row.get("details", []) if not s["correct"]])


def summarize(rows):
    result = prior.summarize(rows)
    traces = [r["diagnostics"] for r in rows if r.get("diagnostics", {}).get("status") == "ok"]
    singles = [s for diag in traces for s in diag["singles"]]
    changes = [c for r in rows for c in r.get("diagnostics", {}).get("changes", [])]
    result.update(trace_scored=len(traces), full_pass=sum(r["full_pass"] == 1 for r in rows),
                  singles=dict(n=sum(s["correct"] for s in singles), d=len(singles)),
                  witness_consistency=dict(n=sum(c["matches_reported_first"] for c in changes), d=len(changes)))
    return result


def _locations(diag):
    """Compare which observations failed, even when a check spans several samples."""
    yield diag["trace_status"]
    yield diag["before_error_samples"], diag["history_error_samples"], diag["history_invalid_order"]
    for row in diag["candidate_errors"]:
        yield "current", row["sample"]
    for row in diag["singles"]:
        if not row["correct"]:
            yield "single", row["change"], row["sample"]
    for row in diag["changes"]:
        for kind in ("extra_samples", "missed_samples"):
            for sample in row[kind]:
                yield kind, row["change"], sample["sample"]
        if not row["matches_reported_first"]:
            yield "witness", row["change"]
        if row["matches_single"] is False:
            yield "single_witness", row["change"]


def _stability(repeats, diagnoses):
    index = {d["ordinal"]: d for d in diagnoses}
    for pair in repeats:
        left, right = index[pair["left_ordinal"]], index[pair["right_ordinal"]]
        same = left["failures"] == right["failures"]
        comparable = left["status"] == right["status"] == "ok"
        location_match = int(same and list(_locations(left)) == list(_locations(right))) if comparable else None
        pair.update(same_failures=int(same), same_trace_status=int(left["trace_status"] == right["trace_status"]),
                    same_error_locations=location_match)


def _ratio(c):
    return f'{c["n"]}/{c["d"]}' if c["d"] else "—"


def describe(meta, diagnoses, pairs, repeats):
    s = meta["overall"]
    lines = ["# R34 尾空格与单开关盲测", "",
             f'{meta["model"]} · {meta["version"]} · low。已签发 {s["issued"]}/24，'
             f'可评分 {s["scored"]}，主卷通过 {s["passed"]}，含单开输出全对 {s["full_pass"]}。'
             f'传输告警 {s["warnings"]}，宿主错误 {s["errors"]}，无回执 {s["unknown"]}，格式无效 {s["invalid"]}。', "",
             f'有效单开记录 {s["trace_scored"]} 份。终态用量覆盖 {s["measured"]} 份，'
             f'合计 {s["tokens"] if s["measured"] else "—"} Token。', "",
             "|材料|主卷|全对|单开值|误报|回归识别|首个证据与自报相符|Token|",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for label, group in [*((prior.LABELS[k], v) for k, v in meta["groups"].items()), ("合计", s)]:
        metrics = group["metrics"]
        lines.append(f'|{label}|{group["passed"]}/{group["scored"]}|{group["full_pass"]}/{group["scored"]}|'
                     f'{_ratio(group["singles"])}|{_ratio(metrics["false_positive_rate"])}|'
                     f'{_ratio(metrics["regression_recall"])}|{_ratio(group["witness_consistency"])}|'
                     f'{group["tokens"] if group["measured"] else "—"}|')
    lines.extend(_comparisons(pairs, repeats))
    lines.extend(_differences(diagnoses))
    return "\n".join(lines) + "\n"


def _comparisons(pairs, repeats):
    lines = ["", "## 同题同轮的材料对照", "",
              "右侧相对左侧。胜负按主卷计算，排除未回收与宿主错误。严格配对另见 strict-pairs.csv。", "",
              "|左侧|右侧|胜|平|负|净增通过|", "|---|---|---:|---:|---:|---:|"]
    for left, right in prior.CONTRASTS:
        if left in campaign.CELLS and right in campaign.CELLS:
            delta = [p["pass_delta"] for p in pairs if p["left"] == left and p["right"] == right]
            lines.append(f"|{prior.LABELS[left]}|{prior.LABELS[right]}|{delta.count(1)}|{delta.count(0)}|"
                         f"{delta.count(-1)}|{sum(delta) if delta else '—'}|")
    located = [p for p in repeats if p["same_error_locations"] is not None]
    lines += ["", f'同输入两轮可比较 {len(repeats)}/12 对，主卷通过状态变化 '
              f'{sum(p["pass_delta"] != 0 for p in repeats)} 对，主卷失败项变化 '
              f'{sum(not p["same_failures"] for p in repeats)} 对。可定位 {len(located)} 对，错误位置或状态变化 '
              f'{sum(not p["same_error_locations"] for p in located)} 对。']
    return lines


def _differences(diagnoses):
    lines = ["", "## 最小差异对照", "", "仅开启 x，依次列出保留与删除一个尾空格的输出。— 表示缺失或越界。", "",
              "|卷|题|材料|期望|实填|单开记录|", "|---:|---|---|---|---|---|"]
    for d in diagnoses:
        pair = d["tail_pair_x"]
        x = evidence34.reference(d["task"])["singles"][0]
        expected = [x[k - 1] for k in evidence34.pair(d["task"])]
        actual = [r["actual"] if not r["out_of_range"] else "—" for r in pair]
        lines.append(f'|{d["ordinal"]}|{d["task"]}|{prior.LABELS[d["cell"]]}|{expected}|'
                     f'{actual or "—"}|{d["trace_status"]}|')
    lines += ["", "## 回归与证据差异", ""]
    issues = []
    for d in diagnoses:
        for c in d["changes"]:
            extra = [v["sample"] for v in c["extra_samples"]]
            missed = [v["sample"] for v in c["missed_samples"]]
            if extra or missed or not c["matches_reported_first"] or c["matches_single"] is False:
                agreement = {True: "相符", False: "不符", None: "无法比较"}[c["matches_single"]]
                issues.append(f'- 第 {d["ordinal"]} 卷，变更 {c["change"]}。误报 {extra}，漏报 {missed}，'
                              f'首个证据与自报集合{"相符" if c["matches_reported_first"] else "不符"}，与单开实填值{agreement}。')
    lines += issues or ["可核对的组合中未发现分类与首次证据差异。"]
    lines += ["", "主卷按原五字段检查。全对另要求 18 个单开值全部正确。"
              "首个证据与自报相符不保证回归集合正确。详细数值见 R34-Diff.json。"
              "材料对照复用答卷，等价题还同时改变了样本顺序，不能分离全部因素。"]
    return lines


def export(session, rows, events, pause):
    diagnoses = [_diagnosis(row) for row in rows]
    scores = [dict(r, trace_status=d["trace_status"], trace_correct=d["trace_correct"],
                   full_pass=None if r["complete"] is None else int(r["complete"] and d["trace_correct"] is True))
              for r, d in zip(rows, diagnoses, strict=True)]
    pairs, repeats = prior.compare(scores)
    _stability(repeats, diagnoses)
    groups = {cell: summarize([r for r in scores if r["cell"] == cell]) for cell in campaign.CELLS}
    meta = dict(session.header, planned=campaign.COUNT, unissued=campaign.COUNT - len(rows), pause=pause,
                overall=summarize(scores), strict=summarize([r for r in scores if r["transport"] == "ok"]),
                groups=groups, pairs=len(pairs), repeats=len(repeats))
    trials = [dict(t.row, metrics=r.get("metrics", {})) for t, r in zip(session.trials, rows)]
    details = [dict(r, **s) for r in scores for s in r.get("details", [])]
    singles = [dict(d, **s) for d in diagnoses for s in d["singles"]]
    files = {
        "REPORT.md": describe(meta, diagnoses, pairs, repeats), "status.json": encode(meta),
        "R34-Diff.json": encode(dict(revision=meta["revision"], plan=meta["plan"], rows=diagnoses)),
        "events.json": encode(events), "trials.json": encode(trials),
        "scores.csv": csv_text(prior._csv_rows(scores, SCORES), SCORES),
        "samples.csv": csv_text(prior._csv_rows(details, prior.DETAILS), prior.DETAILS),
        "singles.csv": csv_text(singles, TRACE),
        "costs.csv": csv_text(prior._costs(scores), prior.COSTS),
        "pairs.csv": csv_text(pairs, prior.PAIRS),
        "strict-pairs.csv": csv_text((p for p in pairs if not p["warning"]), prior.PAIRS),
        "repeats.csv": csv_text(repeats, REPEATS),
    }
    output = session.folder / ARCHIVE
    with TemporaryDirectory(dir=session.folder) as tmp:
        path = Path(tmp) / ARCHIVE
        with ZipFile(path, "w", ZIP_DEFLATED) as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        path.replace(output)
    return meta
