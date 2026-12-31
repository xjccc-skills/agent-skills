"""Compare only verifiable archived rows by ID, independent of the order of either CSV."""
import csv
import json
from pathlib import Path

import visual_review
from trial import ARMS, SCORER


def original_scores(source: Path, plan: dict):
    # Answers and receipts suffice for replay. Never infer old scores from static HTML.
    if not all((source / name).is_file() for name in ("scores.csv", "summary.json", "visual-evidence.json")):
        print("缺少原评分明细、汇总或图版清单，仅复算，不估计前后差异")
        return None
    rows = list(visual_review._scores(source))
    visual_review._source_plan(source, rows)
    saved = visual_review._read_object(source, "visual-evidence.json")
    hashes = visual_review._manifest(source, plan, {})
    if any(saved.get(k) != v for k, v in hashes.items() if k != "records"):
        raise ValueError("原评分明细、计划或汇总已变化，停止复算")
    for row in rows:
        key = row["id"]
        if row["dispatch"] != "unissued" and not (source / "issued" / key).is_file():
            raise ValueError(f"{key} 缺少已签发卷的标记")
        if row["dispatch"] in ("answered", "error") and not (
                (source / "answers" / f"{key}.txt").is_file()
                and (source / "receipts" / f"{key}.json").is_file()):
            raise ValueError(f"{key} 缺少已记录的原答或回执")
    return {r["id"]: r for r in rows}


def compare(previous: dict, results: list[dict], out: Path, source_scorer: str):
    current = {r["id"]: r for r in results}
    if current.keys() != previous.keys():
        raise ValueError("复算编号与原批次不符")
    arms = {a: dict(improved=0, unchanged=0, decreased=0, unavailable=0, delta=0) for a in ARMS}
    path = out / "changes.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["id", "case", "repeat", "arm", "old_status", "new_status",
                         source_scorer, SCORER, "delta", "changed_checks", "model"])
        for key, before in previous.items():
            after = current[key]
            counts = arms[after["arm"]]
            delta = None
            changed = []
            if before["status"] == after["status"] == "rated":
                delta = after["points"] - int(before["points"])
                counts["delta"] += delta
                counts["improved" if delta > 0 else "decreased" if delta < 0 else "unchanged"] += 1
                left, right = json.loads(before["checks"]), after["checks"]
                changed = sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
            else:
                counts["unavailable"] += 1
            writer.writerow([key, after["case"], after["repeat"], after["arm"], before["status"],
                             after["status"], before["points"], after["points"], delta,
                             json.dumps(changed, ensure_ascii=False), after["model"]])
    counts = {k: sum(row[k] for row in arms.values()) for k in ("improved", "unchanged", "decreased", "unavailable")}
    print(f"原答复算 · 升 {counts['improved']} 平 {counts['unchanged']} 降 {counts['decreased']} "
          f"不可比 {counts['unavailable']} · {path}")
    return dict(source_scorer=source_scorer, arms=arms)
