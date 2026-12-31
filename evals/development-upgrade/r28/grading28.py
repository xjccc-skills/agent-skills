"""Keep R27 scores and feedback for the original 114 questions."""
import bootstrap28
import grading27
import tasks28
from paper import decode
from routing28 import PROBES
from scoring import Grade


def review_errors(task, answer):
    scorer = tasks28 if task in tasks28.NEW else grading27
    return scorer.review_errors(task, answer)


def expression_contract(task):
    if task.startswith(("edge-money", "edge-async")):
        # These tasks use the same expression contract as the R27 money and async sets.
        return "hard-" + task.removeprefix("edge-")
    return task


def assess(task, reply, book, reads):
    if task not in tasks28.REFERENCE and task not in PROBES:
        return grading27.assess(task, reply, book, reads)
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
    if task in PROBES:
        wanted = PROBES[task][1]
        return Grade("ok", {"hidden.read": set(reads) == set(wanted),
                            "hidden.content": answer == {k: book.stamps[k] for k in wanted}}, ready), ""
    if answer.keys() != tasks28.REFERENCE[task].keys():
        return Grade("invalid", {}, ready), "fields"
    issue = grading27.constraints(expression_contract(task), answer).get("issue")
    if issue:
        return Grade("invalid", {}, ready), issue
    try:
        checks = tasks28.check(task, answer)
    except (ValueError, RecursionError):
        return Grade("invalid", {}, ready), "fields_or_expression"
    return Grade("ok", checks, ready), ""


def feedback(task, text, reply, grade, issue):
    return grading27.feedback(expression_contract(task), text, reply, grade, issue)
