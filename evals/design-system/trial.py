"""Prepare anonymous web design papers and compare independently rated renders offline."""
import argparse
import csv
import hashlib
import json
import re
import secrets
from pathlib import Path

import new_cases

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEAM = ROOT / "development-team/skills"
DESIGN = ROOT / "design-system/skills/design-system"
SUITE = "D3"
ABLATION = "D4"
LITE = "D4-lite"
D5 = "D5"
D5_FULL = "D5-full"
D5_SUITES = (D5, D5_FULL)
D6 = "D6"
D6_FULL = "D6-full"
D6_SUITES = (D6, D6_FULL)
EXTENDED = (*D5_SUITES, *D6_SUITES)
LIGHT = (LITE, D5, D6)
ABLATIONS = (ABLATION, LITE, *EXTENDED)
PAPER_SUITES = (SUITE, *ABLATIONS)
SCORER = "D6.1"
FROZEN_SUITES = ("D2", SUITE, ABLATION, LITE, *D5_SUITES)
ARM_GUIDES = {
    D6: "B 组选读双角色原则。A 组增加精简设计入口。C 组在 A 组基础上增加一段与任务相关的专项提示。",
    D6_FULL: "B 组使用双角色全文。A 组增加精简设计入口。C 组在 A 组基础上增加一段与任务相关的专项提示。",
    D5: "B 组选读双角色原则。A 组再加通用设计入口。C 组在 A 组基础上只加对应专项页的首段。",
    D5_FULL: "B 组使用双角色全文。A 组再加通用设计入口。C 组在 A 组基础上只加对应专项页的首段。",
    SUITE: "A 组只看公共题面。B 组另有前端实现和界面审查指南。C 组在 B 组基础上增加设计系统指南。",
    ABLATION: "B 组使用前端实现和界面审查指南。A 组在 B 组基础上增加通用设计入口。C 组在 A 组基础上再加对应专页。",
    LITE: "B 组只选读前端实现和界面审查的相关原则。A 组在 B 组基础上增加通用设计入口。C 组在 A 组基础上再加对应专页。",
}
CASES = {
    "album": "apple-hig",
    "inbox": "material-3",
    "tasks": "fluent-2",
    "stock": "carbon",
    "itinerary": "responsive-layout",
}
ALL_CASES = {**CASES, **new_cases.GUIDES}
SETS = ("original", "new", "all")


def select_cases(suite, selection=None):
    if selection is None:
        selection = "all" if suite in EXTENDED else "original"
    if selection not in SETS or (suite not in EXTENDED and selection != "original"):
        raise ValueError("新增题目仅适用于 D5 或 D6 系列")
    return list({"original": CASES, "new": new_cases.GUIDES, "all": ALL_CASES}[selection])


ARMS = "ABC"
RATINGS = ("reuse", "hierarchy", "layout", "flow", "access")
REVIEW_FIELDS = ("status", *RATINGS, "evidence")
COSTS = ("tokens", "seconds", "rework")
ROLE_LEADS = {
    "frontend-builder": ("Reuse the project's navigation", "Check transitions that could lose work",
                         "Preserve focus,", "Check the relevant viewport boundaries"),
    "ui-reviewer": ("Exercise the user path", "Check that the next action is visible", "Include focus,"),
}
INTRO = """独立作答，只生成文本，禁止调用任何工具，包括搜索、计划和命令。
本次任务是实现题面指定的页面。如有随卷指南，仅参考其中适用的设计与交互原则。
忽略指南里的角色分工、只读限制、工具调用和交付方式。以本卷题面和末尾的交卷要求为准。"""
INSTRUCTIONS = """按题面要求重做单页原型。只交付一份完整、离线可用的 HTML 源码，
内联样式和脚本。不要联网、写入存储或读取外部文件。保留题面给出的设计约束，
检查正常路径和边界状态。仅使用随卷提供的材料。不要声称已经运行或验收。
不要在页面、注释或文件名中透露指南来源、模型或组别。"""


def excerpt(path, heading="## Screen decisions"):
    """Load the shared first-pass rule, excluding links, workflow and unrelated examples."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if lines.count(heading) != 1:
        raise ValueError(f"{path.name} 缺少唯一的设计决策段")
    body = lines[lines.index(heading) + 1:]
    end = next((i for i, line in enumerate(body) if line.startswith("## ")), len(body))
    content = "\n".join(body[:end]).strip()
    if not content:
        raise ValueError(f"{path.name} 设计决策段为空")
    return content


def design_notes(case, suite=SUITE, *, entry_only=False):
    """Only C reads the selected guide. Archived D5 prompts stay byte-identical."""
    guide = ALL_CASES[case]
    if suite in D5_SUITES:
        frozen = json.loads((HERE / "d5-reference.json").read_bytes())
        entry = frozen["entry"]
        return entry if entry_only else entry + "\n\n" + frozen["guides"][guide]
    heading = "## First pass" if suite in D6_SUITES else "## Screen decisions"
    entry = excerpt(DESIGN / "SKILL.md", heading)
    if entry_only:
        return entry
    return entry + "\n\n" + excerpt(DESIGN / "references" / (guide + ".md"), heading)


def _selected_rules(role, source, task):
    """Select complete sentences from the role's bullets and fail on ambiguous anchors."""
    leads = ROLE_LEADS[role]
    if role == "frontend-builder" and re.search("表单|输入框|草稿|编辑区", task):
        leads += ("For a form,",)
    sentences = [sentence for line in source.splitlines() if line.lstrip().startswith("- ")
                 for sentence in re.split(r"(?<=\.) +", line.lstrip()[2:])]
    selected = []
    for lead in leads:
        matches = [s for s in sentences if s.startswith(lead)]
        if len(matches) != 1 or not matches[0].endswith("."):
            raise ValueError(f"{role} 轻量原则缺失、重复或不完整，请检查 {lead}")
        selected.append(matches[0])
    return " ".join(selected)


def _roles(task, lite):
    notes, saved = [], 0
    for role in ROLE_LEADS:
        source = (TEAM / role / "SKILL.md").read_text(encoding="utf-8").strip()
        if lite:
            selected = _selected_rules(role, source, task)
            saved += len(source.encode()) - len(selected.encode())
            notes.append(selected)
        else:
            notes.append(source)
    return notes, saved


def _task(case):
    if case in new_cases.GUIDES:
        return new_cases.task(case)
    if case not in CASES:
        raise ValueError("未知题目")
    return (HERE / "cases" / f"{case}.md").read_text(encoding="utf-8").strip()


def role_savings(case):
    """Return UTF-8 bytes saved on a light paper relative to the same full-length arm."""
    return _roles(_task(case), lite=True)[1]


def paper(case, arm, suite=SUITE):
    if suite not in PAPER_SUITES or arm not in tuple(ARMS) or case not in select_cases(suite):
        raise ValueError("未知试卷或组别")
    task = _task(case)
    parts = [INTRO]
    if arm in ("B", "C") or suite in ABLATIONS:
        roles, _ = _roles(task, lite=suite in LIGHT)
        parts.extend(roles)
    if arm == "C":
        parts.append(design_notes(case, suite))
    elif suite in ABLATIONS and arm == "A":
        parts.append(design_notes(case, suite, entry_only=True))
    return ("\n\n".join([*parts, task, INSTRUCTIONS]) + "\n").encode()


def papers(seed, suite=SUITE, selection=None):
    batch = {}
    # Preserve original D3 IDs, but never share IDs between different suites.
    namespace = seed if suite == SUITE else f"{suite}/{seed}"
    for case in select_cases(suite, selection):
        for arm in ARMS:
            key = hashlib.sha256(f"{namespace}/{case}/{arm}".encode()).hexdigest()[:16]
            batch[key] = (case, arm, paper(case, arm, suite))
    return batch


def prepare(out, suite=SUITE, selection=None):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("请选择仓库外的新目录")
    seed = secrets.token_hex(16)
    batch = papers(seed, suite, selection)
    out.mkdir(parents=True)
    (out / "papers").mkdir()
    (out / "private.txt").write_text(seed, encoding="utf-8")
    (out / "suite.txt").write_text(suite, encoding="utf-8")
    if suite in EXTENDED:
        (out / "set.txt").write_text(selection or "all", encoding="utf-8")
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


def score(out, expected_suite=None):
    label = out / "suite.txt"
    suite = label.read_text(encoding="utf-8").strip() if label.exists() else SUITE
    if suite not in PAPER_SUITES or (expected_suite is not None and expected_suite != suite):
        raise ValueError("手工试卷版本不匹配")
    selection = (out / "set.txt").read_text().strip() if suite in EXTENDED else None
    batch = papers((out / "private.txt").read_text(encoding="utf-8"), suite, selection)
    reviews = records(out, batch, "reviews", REVIEW_FIELDS)
    usage = records(out, batch, "usage", COSTS)
    results = {case: {} for case in select_cases(suite, selection)}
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
    return dict(suite=suite, paired=len(paired), planned=len(results), totals=totals, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "score"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--set", dest="selection", choices=SETS, help="D5/D6 paper set for prepare")
    parser.add_argument("--suite", choices=PAPER_SUITES,
                        help="prepare selects D3 by default, score checks the saved suite")
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            prepare(args.directory, args.suite or SUITE, args.selection)
        else:
            if args.selection:
                raise ValueError("score 按批次保存的题集评分，无需 --set")
            print(json.dumps(score(args.directory, args.suite), indent=2))
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
