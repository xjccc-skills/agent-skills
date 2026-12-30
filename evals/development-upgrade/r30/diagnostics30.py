"""R30 diagnostics on scorable answers, without altering the historical grade."""
from dataclasses import replace

import bootstrap30
import challenges27
import engineering27
import engineering28
import logic25
import logic26
import numeric24
import project26
import tasks28
from paper import decode
from routing28 import PROBES


# grading27.feedback appends a local issue. Keep only public input constraints.
_PUBLIC = {name + "。" for name in ("json", "fields", "expression", "fields_or_expression",
                                     "expression_syntax", "expression_field", "expression_format",
                                     "sample_mask", "oversize")}


def public_feedback(feedback):
    body, marker, code = feedback.rpartition("\n请核对公开约束，失败项为 ")
    if marker and code not in _PUBLIC:
        return body
    return feedback


def _contract(task):
    """The edited units differ by family (lines, operators, fields, files)."""
    group, _, name = task.partition("-")
    if task.startswith("eng"):
        project = engineering27.PROJECTS.get(task) or engineering28.PROJECTS[task]
        return project.old, project.patch
    if group == "next" and name in project26.PIPES:
        old = dict(zip(project26.STAGES, project26.PIPES[name][0], strict=True))
        return old, project26.REFERENCE[name]["edits"]
    if group == "next" and name in project26.TEXTS:
        old = dict(enumerate(project26.TEXTS[name][0]))
        return old, dict(project26.REFERENCE[name]["edits"])
    if group == "new":
        case = numeric24.CASES[name]
        return case.original, case.edits
    case = {"plus": logic25.CASES, "next": logic26.CASES, "hard": challenges27.CASES,
            "edge": tasks28.CASES}[group][task if group == "edge" else name]
    return dict(zip(logic25.NAMES, case.old, strict=True)), case.edits


def _unlimited(edits):
    # Include adjacent finite thresholds, so an answer ignoring caps also fails.
    edges = tuple((0, used, 1, 100, cap) for bits in (31, 63, 96)
                  for used in (2**bits - 1, 2**bits) for cap in (None, used, used + 1))
    case = replace(logic25.CASES["money2"], domains=((),), edges=edges)
    return int(all(logic25._boundary(case, logic25._compile(case, edits)).values()))


def annotate(data, prefix, reply):
    task = data["task"]
    issue = prefix + "issue"
    if data[issue] == "fields_or_expression" and task.startswith(("next-simple", "next-repo", "next-proof")):
        data[issue] = "fields"
    values = dict(scope_missing=None, scope_extra=None, scope_redundant=None, unlimited_pass=None)
    if task not in PROBES and data[prefix + "status"] == "ok":
        answer = decode(reply.raw)["answer"]
        if "edits" in answer:
            old, expected = _contract(task)
            edits = dict(answer["edits"])
            values.update(scope_missing=len(expected.keys() - edits.keys()),
                          scope_extra=len(edits.keys() - expected.keys()),
                          scope_redundant=sum(v == old[k] for k, v in edits.items()))
            if task == "plus-money2":
                values["unlimited_pass"] = _unlimited(edits)
    data.update({prefix + k: value for k, value in values.items()})
