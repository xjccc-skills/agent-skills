"""Report denominators and exact paired observations, without private reply text."""
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import bootstrap33
import campaign33 as campaign
from evidence33 import METRICS, aggregate
from paper import encode
from report31 import csv_text

LABELS = dict(bare="仅题面", review_fixed="固定审查", review_demand="按需审查",
              without_fixed="固定移除审查", without_demand="按需移除审查", all_demand="按需三套")
METRIC_LABELS = ("回归识别", "误报", "历史缺陷识别", "执行证据", "错误就绪")
CONTRASTS = (("review_fixed", "review_demand"), ("without_fixed", "without_demand"),
             ("bare", "review_demand"), ("without_demand", "all_demand"),
             ("bare", "without_demand"), ("review_demand", "all_demand"))
COLUMNS = "ordinal id task repeat position cell".split()
SCORES = COLUMNS + ("mode arm level entries pages input_sha256 transport reason status compliant complete "
                    "ready false_ready failures").split()
DETAILS = COLUMNS + ("sample before spec current actual out_of_range correct equals_before "
                     "equals_spec matching_masks").split()
COSTS = COLUMNS + ("guide_bytes prompt_bytes base_input guide_input_delta usage_input usage_cached "
                   "usage_output usage_reasoning usage_tokens elapsed_ns notice_count timeout_notices https_fallback").split()
PAIRS = ("task left right left_ordinal right_ordinal left_repeat right_repeat same_input left_pass "
         "right_pass pass_delta guide_bytes_delta tokens_delta warning").split()


def summarize(rows):
    scored = [r for r in rows if r["complete"] is not None]
    tokens = [r["usage_tokens"] for r in rows if r.get("usage_tokens") is not None]
    seconds = [r["elapsed_ns"] / 1e9 for r in rows if "elapsed_ns" in r]
    return dict(issued=len(rows), scored=len(scored), passed=sum(r["complete"] for r in scored),
                warnings=sum(r["transport"] == "warning" for r in rows),
                errors=sum(r["transport"] == "error" for r in rows),
                unknown=sum(r["transport"] == "unknown" for r in rows),
                invalid=sum(r["status"] == "invalid" for r in rows),
                measured=len(tokens), tokens=sum(tokens) if tokens else None,
                median_seconds=round(median(seconds), 3) if seconds else None,
                notices=sum(r.get("notice_count", 0) for r in rows),
                timeouts=sum(r.get("timeout_notices", 0) for r in rows),
                fallbacks=sum(r.get("https_fallback", 0) for r in rows), metrics=aggregate(rows))


def _csv_rows(rows, columns):
    for row in rows:
        yield {k: encode(row[k]) if isinstance(row.get(k), list) else row.get(k) for k in columns}


def _costs(rows):
    base = {(r["task"], r["repeat"]): r["usage_input"] for r in rows
            if r["cell"] == "bare" and r["transport"] == "ok"}
    for row in rows:
        baseline = base.get((row["task"], row["repeat"]))
        used = row.get("usage_input")
        delta = None
        if row["complete"] is not None and baseline is not None and used is not None:
            delta = used - baseline
        yield dict(row, base_input=baseline, guide_input_delta=delta)


def _pair(left, right):
    a, b = left["usage_tokens"], right["usage_tokens"]
    return dict(task=left["task"], left=left["cell"], right=right["cell"],
                left_ordinal=left["ordinal"], right_ordinal=right["ordinal"],
                left_repeat=left["repeat"], right_repeat=right["repeat"],
                same_input=int(left["input_sha256"] == right["input_sha256"]),
                left_pass=left["complete"], right_pass=right["complete"],
                pass_delta=right["complete"] - left["complete"],
                guide_bytes_delta=right["guide_bytes"] - left["guide_bytes"],
                tokens_delta=None if a is None or b is None else b - a,
                warning=int("warning" in (left["transport"], right["transport"])))


def compare(rows):
    """Evaluate only matched pairs. A missing receipt cannot act as a loss."""
    index = {(r["task"], r["repeat"], r["cell"]): r for r in rows if r["complete"] is not None}
    pairs, repeats = [], []
    for (task, repeat, cell), row in index.items():
        for a, b in CONTRASTS:
            other = index.get((task, repeat, b))
            if cell == a and other:
                pairs.append(_pair(row, other))
        second = index.get((task, 2, cell))
        if repeat == 1 and second:
            pair = _pair(row, second)
            if not pair["same_input"]:
                raise ValueError("重复试题的完整输入不一致")
            repeats.append(pair)
    return pairs, repeats


def _ratio(counts):
    return f'{counts["n"]}/{counts["d"]}' if counts["d"] else "—"


def describe(meta, details, repeats):
    s = meta["overall"]
    lines = ["# R33 双题盲测", "",
             f'{meta["model"]} · {meta["version"]} · low。计划 {campaign.COUNT} 份，'
             f'可评分 {s["scored"]} 份，通过 {s["passed"]} 份，格式无效 {s["invalid"]} 份。'
             f'传输告警 {s["warnings"]} 份，宿主错误 {s["errors"]} 份，'
             f'已签发无回执 {s["unknown"]} 份，尚未发出 {meta["unissued"]} 份。', "",
             f'终态用量覆盖 {s["measured"]} 份，已知合计 {s["tokens"] if s["measured"] else "—"} Token。'
             f'重连提示 {s["notices"]} 条，超时提示 {s["timeouts"]} 条，HTTPS 回退 {s["fallbacks"]} 份。', "",
             "|组别|整卷通过|" + "|".join(METRIC_LABELS) + "|", "|---|" + "---:|" * 6]
    for label, scope in [*((LABELS[k], v) for k, v in meta["groups"].items()), ("合计", s)]:
        cells = [_ratio(scope["metrics"][key]) for key in METRICS]
        lines.append(f'|{label}|{scope["passed"]}/{scope["scored"]}|' + "|".join(cells) + "|")
    changed = [str(r["left_ordinal"]) + "→" + str(r["right_ordinal"]) for r in repeats if r["pass_delta"]]
    lines.extend(["", f"同输入重复对照 {len(repeats)}/12 对，整卷结果变化 {len(changed)} 对。"
                  + ("涉及卷号 " + "、".join(changed) + "。" if changed else ""),
                  "", "错误就绪的分母是自报答对的份数。无有效分母标为 —。格式不合规的卷计整卷失败。"
                  "仅合规卷提供逐样本指标。告警补判保留标记，严格口径见 status.json 和 strict-pairs.csv。", "",
                  "## 候选输出差异", ""])
    wrong = [r for r in details if not r["correct"]]
    if not wrong:
        lines.append("可核对样本中未发现候选错值。其他失败项见 scores.csv。")
    for r in wrong:
        value = r["actual"] if not r["out_of_range"] else "超出导出范围"
        lines.append(f'- 第 {r["ordinal"]} 卷，{LABELS[r["cell"]]}，{r["task"]} 样本 {r["sample"]}。'
                     f'候选应得 {r["current"]}，实填 {value}，规格 {r["spec"]}，原版 {r["before"]}。'
                     f'匹配开关组合 {r["matching_masks"]}。')
    lines += ["", "相同数值可能出自不同开关组合，无法据此判断推理过程。"
              "两题各重复两次，比较用于筛查。材料长度和内容同时变化，不能单独归因。"]
    return "\n".join(lines) + "\n"


def export(session, rows, events, pause):
    strict = [r for r in rows if r["transport"] == "ok"]
    groups = {cell: summarize([r for r in rows if r["cell"] == cell]) for cell in campaign.CELLS}
    pairs, repeats = compare(rows)
    details = [{**{k: r[k] for k in COLUMNS}, **sample} for r in rows for sample in r.get("details", [])]
    overall = summarize(rows)
    meta = dict(session.header, planned=campaign.COUNT, unissued=campaign.COUNT - len(rows), pause=pause,
                overall=overall, strict=summarize(strict), groups=groups, pairs=len(pairs), repeats=len(repeats))
    per_trial = [{**t.row, "metrics": r.get("metrics", {})} for t, r in zip(session.trials, rows)]
    files = {
        "REPORT.md": describe(meta, details, repeats), "status.json": encode(meta),
        "events.json": encode(events), "trials.json": encode(per_trial),
        "scores.csv": csv_text(_csv_rows(rows, SCORES), SCORES),
        "samples.csv": csv_text(_csv_rows(details, DETAILS), DETAILS),
        "costs.csv": csv_text(_costs(rows), COSTS), "pairs.csv": csv_text(pairs, PAIRS),
        "strict-pairs.csv": csv_text((p for p in pairs if not p["warning"]), PAIRS),
        "repeats.csv": csv_text(repeats, PAIRS),
    }
    output = session.folder / "R33-Analysis.zip"
    with TemporaryDirectory(dir=session.folder) as temp:
        path = Path(temp) / output.name
        with ZipFile(path, "w", ZIP_DEFLATED) as archive:
            for name, text in files.items():
                archive.writestr(name, text)
        path.replace(output)
    return meta
