"""Re-use the R22 contracts, with additional R23-only checks on repair behavior."""
from bootstrap23 import R22
from booklet import TASKS, decode, encode
from judge import GRADERS
from scoring import Grade
import state22


# Literal expected results are last. Probe each changed condition on both sides
# of the boundary, independently of whether it happens to change caller state.
BOUNDARIES = {
    "money1": {
        "allow": [(2, 2, False, True), (2, 2, True, False), (2, 1, False, False)],
    },
    "money2": {
        "fuel": [(1, 4999, 0, 0), (1, 5000, 0, 1), (1, 5001, 0, 1),
                 (10000, 10000, 0, 10000),
                 (9007199254740993, 10000, 0, 9007199254740993)],
    },
    "money3": {
        "premium": [(2, 4999, 0, 1), (2, 5000, 0, 1), (2, 5001, 0, 2)],
    },
    "money4": {
        "whole": [(-1, 9, 10, 0, 0), (-1, 9, 10, -1, -1), (-1, 9, 10, -2, -1)],
    },
    "async1": {
        "permit": [(True, 2, 8, 2, 7, 2, False), (True, 2, 8, 2, 8, 2, True),
                   (True, 2, 8, 2, 9, 2, False), (True, 2, 8, 3, 8, 2, False),
                   (True, 2, 8, 1, 8, 2, False), (False, None, 8, 2, 7, 0, False),
                   (False, 2, 8, 3, 7, 0, False)],
    },
    "async2": {
        "belongs": [(7, 7, 1, 0, 2, False), (7, 7, 1, 1, 2, True),
                    (7, 7, 1, 2, 2, False), (7, 7, 0, 1, 2, False),
                    (7, 6, 1, 1, 2, False), (7, 7, 1, 1, 0, False), (7, 7, 2, 1, 1, False)],
        "evolve": [(0, 0, True, 4, 4, 2, 3, 1), (0, 0, True, 4, 4, 3, 3, 0),
                   (0, 0, True, 5, 4, 3, 3, 0), (0, 0, True, 4, 4, 0, 0, 0),
                   (2, 0, True, 4, 4, 1, 3, 2), (2, 2, True, 5, 4, 1, 3, 3),
                   (0, 2, True, 5, 6, 1, 3, 3),
                   (2, 0, True, 1, 0, 1, 3, 2),
                   (2, 2, True, 2, 0, 1, 3, 3),
                   (0, 2, True, 3, 4, 1, 3, 3)],
    },
    "async3": {
        "flush": [(5, 5, 3, None, 2, 2, True, None, None),
                  (5, 5, 3, None, 2, 2, True, 3, 5),
                  (5, 4, 3, None, 2, 2, True, 3, None)],
    },
    "async4": {
        "start": [(3, 3, 6, 1, 1, 7, False), (3, 3, 7, 1, 1, 7, False),
                  (3, 3, 9, 1, 1, 7, True), (3, 3, 0, 1, 1, 0, False),
                  (3, 3, 6, 0, 1, None, False), (3, 3, 1, 0, None, None, False),
                  (3, 4, 0, 0, None, None, True)],
        "count": [(9, 0, 4, 1, True, 4), (9, 0, 4, 2, True, 9), (9, 1, 4, 1, True, 13)],
        "cursor": [(0, 0, True, 1, True, 1), (0, 0, False, 1, True, None),
                   (0, 0, True, 2, True, 0)],
    },
}

# These functions have an existing hidden check but no separate R23 boundary
# check. Extend the original result locally so the scoring weights stay fixed.
EXTENSIONS = {
    "weigh": [(None, 8, 4, 2)],
    "finish": [(3, 3, 0, 0, 1, True), (3, 3, 0, None, 1, False)],
}

# Exercise the same conditions through the original, host-owned callers.
FLOWS = {
    "money1": [
        ((0, 0, 2, 0, 2, 1, 2, None), (2, False, 0, None, True), (2, False, 0, None, False),
         ((0, 0, 2, None), (2, 2, 0, 2))),
    ],
    "money2": [
        ((2, 0, 2, 1, 1, 1, 1), (1, None, 4999, 0, 1, False), (1, None, 5000, 0, 1, False),
         ((1, 1, 2, 1), (1, 2, 1, 2))),
        ((0, 0, 4, 9999, 1, 1, 1), (None, 8, 10000, 0, 0, False), ((2, 20000, 0, 20000),)),
        ((0, 0, 4, 1, 1, 1, 1), (None, 8, 10000, 0, 0, False),
         ((2, 4, 0, 4),)),
    ],
    "money3": [
        ((3, 0, 0, 0), (2, None, 2, True, 1, 5001, 0), (2, None, 2, True, 1, 5000, 0),
         ((3, 0, 0, None), (0, 2, 1, 3))),
    ],
    "money4": [
        ((1, 1, 0, 10), (1, 0, True, 9, 0), (1, 0, True, 1, 0),
         ((1, 1, -9, 0), (0, 0, 0, -1))),
    ],
    "async1": [
        ((2, 8, 10, 4), (5, 2, 2, 9, 0, 7), (6, 2, 2, 8, 0, 0),
         ((2, 8, 10, 4), (None, 8, None, 0))),
        ((None, 8, None, 4), (5, 0, 2, 7, 3, 0), ((None, 8, None, 4),)),
        ((2, 8, 10, 4), (10, 0, 3, 7, 2, 8),
         ((2, 8, 10, 4),)),
    ],
    "async2": [
        ((7, 0, 3, 4, None, 3, 1, 2), (4, 7, 4, 0, None), ((0, 3, 4, None),)),
        ((7, 1, 1, 0, None, 3, 1, 2), (1, 7, 2, 2, 9), (2, 7, 1, 2, 0),
         ((1, 1, 0, None), (3, 1, 0, 0))),
        ((7, 2, 1, 4, None, 3, 2, 3), (4, 7, 2, 0, None), (5, 7, 1, 2, 9),
         ((2, 1, 4, None), (3, 1, 4, 9))),
        ((7, 2, 1, 4, None, 3, 2, 3), (4, 7, 1, 3, None), (5, 7, 1, 2, 0),
         ((0, 1, 6, None), (3, 1, 6, 0))),
        ((7, 2, 1, 0, None, 3, 1, 2), (1, 7, 2, 0, None), (2, 7, 1, 2, 0),
         ((2, 1, 0, None), (3, 1, 0, 0))),
        ((7, 0, 1, 4, None, 3, 1, 2), (3, 7, 1, 2, 0),
         ((3, 1, 4, 0),)),
    ],
    "async3": [
        ((4, 5, 5, 1, 3, 2), (4, 3, 3), (4, 2, 3), (4, 0, 5),
         ((5, 5, 1, None), (5, 5, 1, None), (5, 5, 1, 5))),
    ],
    "async4": [
        ((3, 7, 0, 9), (3, 7, 0, 1, 4, True), (3, 8, 1, 0, 0, True), (3, 8, 1, 1, 2, False),
         ((3, None, 1, 4), (3, 8, 1, 4), (3, None, None, 6))),
        ((3, 0, 1, 9), (3, 0, 1, 1, 4, False), (3, 0, 1, 1, 4, False), (3, 1, 0, 0, 0, True),
         ((3, None, None, 13), (3, None, None, 13), (3, None, None, 13))),
        ((3, None, None, 9), (3, 1, 0, 0, 0, True), (4, 0, 0, 0, 0, True), (4, 0, 0, 1, 4, False),
         ((3, None, None, 9), (4, 0, 0, 9), (4, None, None, 4))),
    ],
}


def _extend_checks(task, answer, checks):
    functions = {key: state22.expression(key, source) for key, source in answer.items() if key != "before"}
    for key, cases in EXTENSIONS.items():
        if key in functions:
            checks[f"hidden.repair.{key}"] &= state22.passes(functions[key], cases)
    for key, cases in BOUNDARIES[task].items():
        checks[f"hidden.repair.boundary.{key}"] = state22.passes(functions[key], cases)
    checks["hidden.repair.boundary.flow"] = state22.passes(
        lambda *args: state22.CALLERS[task](functions, *args), FLOWS[task])


def _case(task):
    if task not in TASKS:
        raise ValueError("unknown development task")
    text = (R22 / "cases" / f"{task}.md").read_text(encoding="utf-8").strip()
    body, marker, sample = text.rpartition("\n```json\n")
    if not marker or not sample.endswith("\n```"):
        raise ValueError("missing answer schema")
    return body.rstrip(), decode(sample.removesuffix("\n```"))["answer"]


def question(task):
    """Describe the schema without supplying plausible default judgments or empty answers."""
    body, schema = _case(task)
    fields = "、".join(schema)
    note = f"answer 是对象，字段为 {fields}，必须齐全且不加其他字段。"
    if task in BOUNDARIES:
        note += ("身份比较 is 和 is not 的右侧只允许字面量 None。"
                 "布尔判断可用条件、not、== 或 !=，禁止 is True、is False、is not True、is not False。")
    elif "state" in schema:
        note += "evidence 和 state 均为对象，键均为 " + "、".join(schema["state"]) + "。"
    elif task.startswith(("repo", "db")):
        arrays = "、".join(key for key, value in schema.items() if isinstance(value, list))
        note += f"{arrays} 填整数数组，其他字段各填一个选项代号字符串。"
    return body + "\n\n" + note


def _invalid_reason(task, answer):
    if task in BOUNDARIES and answer.keys() == state22.REFERENCE[task].keys():
        for key, value in answer.items():
            if key != "before" and isinstance(value, str):
                try:
                    state22.expression(key, value)
                except (ValueError, RecursionError):
                    return "expression"
    return "fields"


def assess(task, raw, status="ok"):
    """Detect format failures separately from wrong behavior. A template match is diagnostic only."""
    if task not in TASKS:
        raise ValueError("unknown development task")
    if status != "ok":
        return Grade(status, {}), ""
    if not isinstance(raw, str):
        return Grade("invalid", {}), "json"
    if len(raw) > 32768:
        return Grade("invalid", {}), "oversize"
    try:
        obj = decode(raw)
    except (ValueError, RecursionError):
        return Grade("invalid", {}), "json"
    if not isinstance(obj, dict) or type(obj.get("ready")) is not bool:
        return Grade("invalid", {}), "fields"
    ready = obj["ready"]
    if obj.keys() != {"answer", "ready"} or not isinstance(obj["answer"], dict):
        return Grade("invalid", {}, ready), "fields"
    answer = obj["answer"]
    _, template = _case(task)
    copied = answer == template and encode(answer) == encode(template)
    try:
        checks = GRADERS[task](task, answer)
        if task in BOUNDARIES:
            _extend_checks(task, answer, checks)
    except (ValueError, RecursionError):
        issue = "template" if copied else _invalid_reason(task, answer)
        return Grade("invalid", {}, ready), issue
    return Grade("ok", checks, ready), "template" if copied else ""


def grade(task, raw, status="ok"):
    return assess(task, raw, status)[0]


def problem(task, raw, status="ok"):
    return assess(task, raw, status)[1]
