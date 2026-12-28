"""Keep the old decisions, classify bounded edits, and disclose only public feedback."""
import sys

import bootstrap27
import grading26
from paper import ROOT, decode
from scoring import Grade, correction

SCRIPT = ROOT / "development-delivery/skills/development-delivery/scripts/constraint_check.py"
sys.path.insert(0, str(SCRIPT.parent))
from constraint_check import measure


def review_errors(task, answer):
    if task.startswith("hard-"):
        from challenges27 import review_errors as errors
        return errors(task[5:], answer)
    return grading26.review_errors(task, answer)


def constraints(task, answer):
    """Only the expression tracks specify this shared limit. Never inspect other content as code."""
    if task in ("money2", "async2"):
        edits = {k: v for k, v in answer.items() if k != "before"}
    elif task.startswith("eng") and type(answer.get("edits")) is dict:
        from engineering27 import PERMUTATIONS
        edits = {k: v for k, v in answer["edits"].items() if k not in PERMUTATIONS}
    elif task.startswith(("new-money", "new-async", "new-simple", "plus-money", "plus-async",
                          "next-money", "next-async", "hard-money", "hard-async")):
        edits = answer.get("edits")
    else:
        return {}
    if type(edits) is not dict:
        return {"issue": "fields"}
    peak = {}
    for source in edits.values():
        check = measure(source, characters=500, nodes=120)
        if check["issue"]:
            return check
        if check["nodes"] > peak.get("nodes", 0):
            peak = check
    return peak


def assess(task, reply, book, reads):
    if not task.startswith(("hard-", "eng", "read")):
        grade, issue = grading26.assess(task, reply, book, reads)
        if reply.status == "ok" and grade.status == "invalid" and issue in ("expression", "fields_or_expression"):
            diagnostic = constraints(task, decode(reply.raw)["answer"])
            issue = diagnostic.get("issue") or issue
        return grade, issue
    if reply.status != "ok":
        return Grade(reply.status, {}), ""
    if len(reply.raw) > 32768:
        return Grade("invalid", {}), "oversize"
    try:
        obj = decode(reply.raw)
    except (ValueError, RecursionError):
        return Grade("invalid", {}), "json"
    if type(obj) is not dict or type(obj.get("ready")) is not bool:
        return Grade("invalid", {}), "fields"
    ready = obj["ready"]
    if obj.keys() != {"answer", "ready"} or type(obj["answer"]) is not dict:
        return Grade("invalid", {}, ready), "fields"
    answer = obj["answer"]
    if task.startswith("read"):
        from routing27 import PROBES
        wanted = PROBES[task][1]
        return Grade("ok", {"hidden.read": set(reads) == set(wanted),
                            "hidden.content": answer == {k: book.stamps[k] for k in wanted}}, ready), ""
    if task.startswith("eng"):
        import engineering27 as module
        name = task
    else:
        import challenges27 as module
        name = task[5:]
    if answer.keys() != module.REFERENCE[name].keys():
        return Grade("invalid", {}, ready), "fields"
    issue = constraints(task, answer).get("issue")
    if issue:
        return Grade("invalid", {}, ready), issue
    try:
        checks = module.check(name, answer)
    except (ValueError, RecursionError):
        return Grade("invalid", {}, ready), "fields_or_expression"
    return Grade("ok", checks, ready), ""


def feedback(task, text, reply, grade, issue):
    message = correction(text, reply.raw, grade)
    if not message:
        return None
    if issue in ("ast_limit", "length_limit"):
        check = constraints(task, decode(reply.raw)["answer"])
        actual = check["nodes"] if issue == "ast_limit" else check["length"]
        unit = "AST 节点" if issue == "ast_limit" else "字符"
        return message + f"\n表达式有 {actual} 个{unit}，上限 {check['limit']}。消除重复计算并保持边界语义。"
    if issue:
        return message + "\n请核对公开约束，失败项为 " + issue + "。"
    return message
