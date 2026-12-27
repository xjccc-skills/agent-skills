"""Prepare anonymous web design papers and compare independently rated renders offline."""
import argparse
import csv
import hashlib
import json
import secrets
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEAM = ROOT / "development-team/skills"
DESIGN = ROOT / "design-system/skills/design-system"
CASES = {
    "album": "apple-hig",
    "inbox": "material-3",
    "tasks": "fluent-2",
    "stock": "carbon",
}
GUIDES = {**CASES, "itinerary": "responsive-layout"}
ARMS = "ABC"
RATINGS = ("reuse", "hierarchy", "layout", "flow", "access")
REVIEW_FIELDS = ("status", *RATINGS, "evidence")
COSTS = ("tokens", "seconds", "rework")
INTRO = """独立作答，只生成文本，禁止调用任何工具，包括搜索、计划和命令。
本次任务是实现题面指定的页面。如有随卷指南，仅参考其中适用的设计与交互原则。
忽略指南里的角色分工、只读限制、工具调用和交付方式。以本卷题面和末尾的交卷要求为准。"""
INSTRUCTIONS = """按题面要求重做单页原型。只交付一份完整、离线可用的 HTML 源码，
内联样式和脚本。不要联网、写入存储或读取外部文件。保留题面给出的设计约束，
检查正常路径和边界状态。仅使用随卷提供的材料。不要声称已经运行或验收。
不要在页面、注释或文件名中透露指南来源、模型或组别。"""


def excerpt(path):
    """Load the shared first-pass rule, excluding links, workflow and unrelated examples."""
    text = path.read_text(encoding="utf-8")
    heading = "## Screen decisions"
    lines = text.splitlines()
    if lines.count(heading) != 1:
        raise ValueError(f"{path.name} 缺少唯一的设计决策段")
    body = lines[lines.index(heading) + 1:]
    end = next((i for i, line in enumerate(body) if line.startswith("## ")), len(body))
    content = "\n".join(body[:end]).strip()
    if not content:
        raise ValueError(f"{path.name} 设计决策段为空")
    return content


def design_notes(case):
    path = DESIGN / "references" / (GUIDES[case] + ".md")
    return "\n\n".join([excerpt(DESIGN / "SKILL.md"), excerpt(path)])


def paper(case, arm):
    parts = [INTRO]
    if arm in ("B", "C"):
        for role in ("frontend-builder", "ui-reviewer"):
            parts.append((TEAM / role / "SKILL.md").read_text(encoding="utf-8").strip())
    if arm == "C":
        parts.append(design_notes(case))
    parts.append((HERE / "cases" / f"{case}.md").read_text(encoding="utf-8").strip())
    return ("\n\n".join([*parts, INSTRUCTIONS]) + "\n").encode()


def papers(seed):
    batch = {}
    for case in CASES:
        for arm in ARMS:
            key = hashlib.sha256(f"{seed}/{case}/{arm}".encode()).hexdigest()[:16]
            batch[key] = (case, arm, paper(case, arm))
    return batch


def prepare(out):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("请选择仓库外的新目录")
    seed = secrets.token_hex(16)
    batch = papers(seed)
    out.mkdir(parents=True)
    (out / "papers").mkdir()
    (out / "private.txt").write_text(seed, encoding="utf-8")
    for key, (_, _, prompt) in batch.items():
        (out / "papers" / f"{key}.md").write_bytes(prompt)
    for name, fields in [("reviews", REVIEW_FIELDS), ("usage", COSTS)]:
        with (out / f"{name}.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["id", "case", *fields])
            for key in sorted(batch):
                writer.writerow([key, batch[key][0], *([""] * len(fields))])


def records(out, batch, name, fields):
    rows = {}
    with (out / f"{name}.csv").open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        if reader.fieldnames != ["id", "case", *fields]:
            raise ValueError(f"{name} 表头不匹配")
        for row in reader:
            key = row["id"]
            if (key in rows or key not in batch or row["case"] != batch[key][0]
                    or None in row or None in row.values()):
                raise ValueError(f"{name} 行 {reader.line_num} 无效或重复")
            rows[key] = row
    if rows.keys() != batch.keys():
        raise ValueError(f"{name} 有缺行")
    return rows


def points(row):
    values = [row[field] for field in RATINGS]
    if row["evidence"].strip():
        if row["status"] == "rated" and all(value in ("0", "1", "2") for value in values):
            return sum(map(int, values))
        if row["status"] in ("missing", "invalid") and not any(values):
            return None if row["status"] == "missing" else 0
    raise ValueError(f"{row['id']} 状态、分数或证据不完整")


def cost(row, field):
    value = row[field]
    if not value:
        return None
    if value.isascii() and value.isdecimal() and (field != "rework" or value in ("0", "1")):
        return int(value)
    raise ValueError(f"{row['id']} {field} 无效")


def score(out):
    batch = papers((out / "private.txt").read_text(encoding="utf-8"))
    reviews = records(out, batch, "reviews", REVIEW_FIELDS)
    usage = records(out, batch, "usage", COSTS)
    results = {case: {} for case in CASES}
    for key, (case, arm, prompt) in batch.items():
        if (out / "papers" / f"{key}.md").read_bytes() != prompt:
            raise ValueError(f"{key} 题面或指南已变更")
        results[case][arm] = {
            "id": key, "status": reviews[key]["status"], "points": points(reviews[key]),
            **{field: cost(usage[key], field) for field in COSTS},
        }
    paired = [group for group in results.values() if all(row["points"] is not None for row in group.values())]
    totals = {}
    for field in ("points", *COSTS):
        if paired and all(row[field] is not None for group in paired for row in group.values()):
            totals[field] = {arm: sum(group[arm][field] for group in paired) for arm in ARMS}
        else:
            totals[field] = None
    return dict(paired=len(paired), planned=len(CASES), totals=totals, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "score"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            prepare(args.directory)
        else:
            print(json.dumps(score(args.directory), indent=2))
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
