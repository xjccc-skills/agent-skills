"""Separate recorded cost from answer acceptance and immutable R31 decisions."""
from statistics import median
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import bootstrap32
import native32
from paper import digest, encode
import report31

SCORES = ("ordinal source cli original_status original_complete transport notice_count timeout_notices https_fallback".split()
          + [k for k in report31.FIELDS if k not in
             ("tokens", "input_tokens", "output_tokens", "cached_input_tokens", "reasoning_output_tokens")])
COSTS = ("ordinal source stage task mode arm cli transport base_ordinal public_bytes guide_bytes "
         "separator_bytes prompt_bytes base_input guide_input_delta usage_input usage_cached "
         "usage_output usage_reasoning usage_tokens elapsed_ns reconnects notice_count").split()


def costs(origin, rows):
    # A includes system/host context and the public prompt. It is not a tokenizer for the guide.
    keys, baselines = {}, {}
    for row in rows:
        i = row["ordinal"]
        trial = origin.trials[i]
        public = trial.book.opening(dict(trial.row, arm="A")).text.encode()
        key = (row["source"], row["cli"], digest(public))
        keys[i] = key, len(public)
        if (row["arm"] == "A" and row["transport"] == "ok" and row["usage_input"] is not None
                and trial.paper.text.encode() == public):
            baselines[key] = i, row["usage_input"]
    for row in rows:
        trial = origin.trials[row["ordinal"]]
        key, size = keys[row["ordinal"]]
        ordinal, base = baselines.get(key, (None, None))
        actual = row["usage_input"]
        delta = None if None in (base, actual) or row["transport"] == "error" else actual - base
        prompt = len(trial.paper.text.encode())
        yield dict(row, base_ordinal=ordinal, public_bytes=size, guide_bytes=trial.paper.guide_bytes,
                   separator_bytes=prompt - size - trial.paper.guide_bytes, prompt_bytes=prompt,
                   base_input=base, guide_input_delta=delta)


def totals(rows):
    measured = [r["usage_tokens"] for r in rows if r["usage_tokens"] is not None]
    times = [r["elapsed_ns"] for r in rows if r["elapsed_ns"] is not None]
    valid = [r for r in rows if r["transport"] != "error"]
    return dict(receipts=len(rows), measured=len(measured), tokens=sum(measured) if measured else None,
                median_seconds=round(median(times) / 1e9, 3) if times else None,
                scored=len(valid), passed=sum(r["complete"] for r in valid),
                warnings=sum(r["transport"] == "warning" for r in rows),
                timeouts=sum(r["timeout_notices"] for r in rows), fallbacks=sum(r["https_fallback"] for r in rows),
                notices=sum(r["notice_count"] for r in rows), recognized=sum(r["reconnects"] for r in rows))


def describe(meta, rows):
    summary, old = meta["formal"], meta["original"]
    lines = ["# R32 续测结果", "",
             f'型号 {meta["model"]}。R31 的预检不计正式分。原正式计分 {old["official_passed"]}/'
             f'{old["official_scored"]}，原完整对照组 {old["paired_blocks"]} 组，原记录保持不变。', "",
             f'正式计划 20 份，收到 {summary["receipts"]} 份回执，已发未知 {len(meta["unknown"])} 份，'
             f'未发 {meta["unissued"]} 份。计入离线判定后通过 {summary["passed"]}/{summary["scored"]}，'
             f'其中 {summary["warnings"]} 份按传输告警单列补判。', "",
             "|范围|回执|计量份数|已知 Token|重连提示|已识别|超时提示|HTTPS 回退份数|耗时中位秒|",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for label, key in (("原预检", "check"), ("原正式", "previous"), ("本次续测", "continued"),
                       ("正式合计", "formal"), ("含预检", "all")):
        s = meta[key]
        cells = [s[k] for k in ("receipts", "measured", "tokens", "notices", "recognized", "timeouts", "fallbacks", "median_seconds")]
        lines.append("|" + label + "|" + "|".join(str(v) if v is not None else "—" for v in cells) + "|")
    lines.extend(["", "传输错误不计内容分。终态用量有效就计入，包括拒收卷。缺失用量留空。"
                  "带告警的完整末答经原评分器复核后进入内容对照，严格对照另列，均须同题整组齐全。", "",
                  "costs.csv 中 base_input 是同来源、同 CLI 和同一公共题面的 A 组输入，含基础上下文。"
                  "guide_input_delta 是输入相对 A 的实测差值，可能含本机上下文波动。不能单独量出系统指令。"
                  "缓存属于输入，推理属于输出，不能再加一次。字节与 Token 分列。", "",
                  "A 为仅题面，C 为完整材料，D、R、T 分别移除交付、审查、协作。"
                  "配对差值取右减左。不同 CLI 的配对标明版本差异，不能据此单独归因于指南。", "",
                  "|序号|来源|题目|方式|组|传输|判定|", "|---:|---|---|---|---|---|---|"])
    for r in rows:
        result = "未评分" if r["transport"] == "error" else "通过" if r["complete"] else "未过"
        lines.append(f'|{r["ordinal"]}|{r["source"]}|{r["task"]}|{r["mode"]}|{r["arm"]}|{r["transport"]}|{result}|')
    return "\n".join(lines) + "\n"


def comparisons(rows):
    for pair in report31.pairs(rows):
        group = [r for r in rows if (r["task"], r["stage"]) == (pair["task"], pair["stage"])]
        yield dict(pair, block_warning=int(any(r["transport"] == "warning" for r in group)),
                   mixed_cli=int(len({r["cli"] for r in group}) > 1))


def export(out, origin, snapshot, revision):
    rows = snapshot.rows
    formal = rows[1:]
    review = origin.review
    meta = dict(revision=revision, source_revision=origin.meta["revision"], plan=origin.meta["plan"],
                model=origin.meta["model"], effort="low", strategy=native32.STRATEGY,
                original={k: v for k, v in review.items() if k != "local_diagnostic"},
                prior_review_verified=origin.review_found, pause=snapshot.pause, planned=20,
                unknown=snapshot.unknown, unissued=20 - len(formal) - len(snapshot.unknown),
                all=totals(rows), check=totals(rows[:1]), formal=totals(formal),
                previous=totals(formal[:3]), continued=totals(formal[3:]))
    pair_fields = report31.PAIR_FIELDS + ["block_warning", "mixed_cli"]
    strict = [r for r in rows if r["transport"] == "ok"]
    files = {"status.json": encode(meta), "events.json": encode(snapshot.events),
             "R31-Review.json": encode(review), "REPORT.md": describe(meta, formal),
             "scores.csv": report31.csv_text(report31.score_rows(rows), SCORES),
             "costs.csv": report31.csv_text(costs(origin, rows), COSTS),
             "pairs.csv": report31.csv_text(comparisons(rows), pair_fields),
             "strict-pairs.csv": report31.csv_text(comparisons(strict), pair_fields)}
    path = out / "R32-Analysis.zip"
    with TemporaryDirectory(dir=out) as folder:
        temp = Path(folder) / path.name
        with ZipFile(temp, "w", ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        temp.replace(path)
    return meta
