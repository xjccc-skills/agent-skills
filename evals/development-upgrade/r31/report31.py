"""Export measured fields only. Compare complete blocks within the same batch."""
from collections import defaultdict
import csv
from io import StringIO
from statistics import median
from zipfile import ZipFile, ZIP_DEFLATED

import campaign31 as c
import journal31
from paper import encode
import report30

FIELDS = ("stage task mode arm id position level status reason compliant complete ready false_ready "
          "issue first_failures review_scored review_misses false_positives scope_missing scope_extra scope_redundant "
          "unlimited_pass first_guide_bytes input_sha256 reconnects elapsed_ns input_tokens output_tokens "
          "cached_input_tokens reasoning_output_tokens tokens").split()
PAIR_FIELDS = "stage task left right removed same_input left_pass right_pass delta guide_bytes_delta tokens_delta".split()


def score_rows(rows):
    for row in rows:
        yield row if row["review_scored"] else dict(row, review_misses=None, false_positives=None)


def csv_text(rows, fields):
    result = StringIO()
    writer = csv.DictWriter(result, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return result.getvalue()


def pairs(rows):
    groups = defaultdict(dict)
    for row in rows:
        if row["stage"] != "check" and not journal31.stop(row):
            groups[row["stage"], row["task"]][row["mode"], row["arm"]] = row
    for (stage, task), group in groups.items():
        if group.keys() != c.CELLS[stage]:
            continue
        for left, right in report30.comparisons(sorted(group), dict(stage=stage, study=stage)):
            a, b = group[left], group[right]
            tokens = None if None in (a["tokens"], b["tokens"]) else b["tokens"] - a["tokens"]
            yield dict(stage=stage, task=task, left="-".join(left), right="-".join(right),
                       removed=c.m.base.REMOVED.get(left[1], "") if right[1] == "C" else "",
                       same_input=int(a["input_sha256"] == b["input_sha256"]),
                       left_pass=a["complete"], right_pass=b["complete"], delta=b["complete"] - a["complete"],
                       guide_bytes_delta=b["first_guide_bytes"] - a["first_guide_bytes"], tokens_delta=tokens)


def describe(index, meta, rows):
    first = rows[0] if rows else None
    gate = "未收到" if first is None else "通过" if first["complete"] else first["reason"] or "未通过"
    trials = rows[1:]
    scored = [r for r in trials if not journal31.stop(r)]
    times = [r["elapsed_ns"] / 1e9 for r in trials if r["elapsed_ns"] is not None]
    timing = f"{median(times):.1f} 秒" if times else "未知"
    measured = [r["tokens"] for r in trials if r["tokens"] is not None]
    tokens = str(sum(measured)) if measured else "未知"
    success = f'{sum(r["complete"] for r in scored)}/{len(scored)}' if scored else "暂无"
    return [f'## 第 {index} 批 · {meta["model"]} · {meta["version"]}', "",
            f'预检{gate}。正式计划 {meta["planned"]} 份，收到回执 {len(trials)} 份，'
            f'宿主错误 {len(trials)-len(scored)} 份，可评分首答通过 {success}。',
            f'含预检共 {int(bool(meta["unknown"]))} 份已发状态未知，{meta["unissued"]} 份未发。'
            f'正式回执耗时中位数 {timing}，重连 {sum(r["reconnects"] for r in trials)} 次。'
            f'已计量 {len(measured)} 份，合计 Token {tokens}。', "",
            "| 任务 | 模式 | 组 | 结果 | 指南字节 |", "|---|---|---|---|---:|",
            *(f'| {r["task"]} | {r["mode"]} | {r["arm"]} | '
              f'{r["reason"] or ("通过" if r["complete"] else "未通过")} | {r["first_guide_bytes"]} |'
              for r in trials), ""]


def export(base, batches):
    path = base / "R31-Analysis.zip"
    temp = path.with_suffix(".part")
    lines = ["# R31 逐题盲测", "", "每批独立。无效答卷计失败，预检、宿主异常和缺卷不计首答成绩。"
             "仅完整对照组进入 pairs.csv，差值为右减左。A 仅题面，C 完整，D/R/T 依次移除交付、审查、协作。"
             "same_input=1 表示题面相同。指南字节不代表实际 Token。", ""]
    with ZipFile(temp, "w", ZIP_DEFLATED) as z:
        for i, (meta, rows, events) in enumerate(batches, 1):
            prefix = f"round-{i:04d}/"
            z.writestr(prefix + "status.json", encode(meta))
            z.writestr(prefix + "events.json", encode(events))
            z.writestr(prefix + "scores.csv", csv_text(score_rows(rows), FIELDS))
            z.writestr(prefix + "pairs.csv", csv_text(pairs(rows), PAIR_FIELDS))
            lines.extend(describe(i, meta, rows))
        z.writestr("REPORT.md", "\n".join(lines))
    temp.replace(path)
    print("已导出 R31-Analysis.zip。只需分享此文件。")
