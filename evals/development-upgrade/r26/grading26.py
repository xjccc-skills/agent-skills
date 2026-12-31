"""R26 grading. Reuse frozen R25 checks, with additional hidden boundary witnesses."""
from dataclasses import replace

import bootstrap26
import evidence24
import logic25
import logic26
import review22
import trials25
from paper import decode
from scoring import Grade

# Independent writers receive the reference decision, just as on the original edges.
EXTRA = {
    "money1": ((2**40, 2**31 - 1, 2, 0, None, True), (2**45, 0, 2**32, 1, 0, False)),
    "money2": ((0, 2**31 - 1, 2, 100, None), (2**35, 2**35, -1, 100, None)),
    "money3": ((2**31 - 1, 0, 4, 2, None, False), (0, 1, 2**34, 3, 0, True)),
    "async1": ((5, None, 1, 5, 2**32 + 3, True), (2**33, 2**32, 2, 2**33, 0, True)),
    "async4": ((1, None, 2**32 + 3, True, True), (2**34, None, 2**34 + 1, True, False)),
}


def review_errors(task, answer):
    """Count missed and spurious samples separately, including joint changes."""
    name = task.split("-")[-1]
    if task.startswith("next-"):
        return logic26.review_errors(name, answer)
    if task.startswith("new-"):
        if any(type(v) is not int or not 0 <= v < 64 for v in answer["faults"]):
            raise ValueError("invalid sample mask")
        pairs = zip(evidence24.REFERENCE[name]["faults"], answer["faults"], strict=True)
        missing = extra = 0
        for expected, reported in pairs:
            missing += (expected & ~reported).bit_count()
            extra += (reported & ~expected).bit_count()
        return missing, extra
    if task.startswith("plus-"):
        pairs = zip(logic25.REFERENCE[name]["faults"], answer["faults"], strict=True)
    else:
        reference = review22.REFERENCE[name]
        pairs = [(reference[k], answer[k]) for k in ("findings", "joint")]
    missing = extra = 0
    for expected, reported in pairs:
        missing += len(set(expected) - set(reported))
        extra += len(set(reported) - set(expected))
    return missing, extra


def assess(task, reply, book, reads):
    from materials26 import NEW, PROBES, expected

    if task not in NEW and task not in PROBES:
        grade, issue = trials25.assess(task, reply, book, reads)
        name = task.removeprefix("plus-")
        if grade.status == "ok" and task.startswith("new-review"):
            if any(not 0 <= x < 64 for x in decode(reply.raw)["answer"]["faults"]):
                return Grade("invalid", {}, grade.ready), "sample_mask"
        if grade.status == "ok" and task.startswith("plus-") and name in EXTRA:
            case = replace(logic25.CASES[name], domains=((),), edges=EXTRA[name])
            functions = logic25._compile(case, decode(reply.raw)["answer"]["edits"])
            checks = logic25._boundary(case, functions)
            grade = replace(grade, checks={k: v and checks.get(k, True) for k, v in grade.checks.items()})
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
    try:
        if task in PROBES:
            wanted = expected(task)
            checks = {"hidden.read": set(reads) == set(wanted),
                      "hidden.content": answer == {k: book.stamps[k] for k in wanted}}
        else:
            checks = NEW[task].check(task[5:], answer)
    except (ValueError, RecursionError):
        return Grade("invalid", {}, ready), "fields_or_expression"
    return Grade("ok", checks, ready), ""
