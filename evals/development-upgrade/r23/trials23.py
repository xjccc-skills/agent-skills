"""Use the same phase transitions during dispatch and offline replay."""
import bootstrap23
from booklet import topic
from paper import encode
from scoring import correction, measured_sum
from judge import parts
from hosts import COUNTERS
from selection import MENU
import grading23
from materials23 import ROUTES, selection


def trial(docs, row, opening, ask):
    task, arm = row["task"], row["arm"]
    calls = {}
    sent = {}

    def send(phase, paper):
        calls[phase] = ask(row, phase, paper)
        if calls[phase].status != "missing":
            sent[phase] = paper.metadata()
        return calls[phase]

    paper = opening
    route = pages = None
    issue = first_issue = ""
    if task in ROUTES or (docs.config["dynamic"] and arm != "A"):
        reply = send("select", paper)
        route, pages = selection(task, reply.raw, reply.status)
        if task in ROUTES or pages is None:
            issue = "selection" if route.status == "invalid" else ""
            return result(row, calls, sent, route, pages, route, route, issue, issue)
        paper = docs.development(task, arm, pages)

    reply = send("first", paper)
    first, first_issue = grading23.assess(task, reply.raw, reply.status)
    final, issue = first, first_issue
    followup = correction(paper.text, reply.raw, first) if docs.config["retry"] else None
    if followup:
        next_paper = docs.retry(row, paper, followup)
        more = send("retry", next_paper)
        final, issue = grading23.assess(task, more.raw, more.status)
    return result(row, calls, sent, route, pages, first, final, first_issue, issue)


def diagnostics(grade, development):
    """Only a scored development answer can fail hidden development checks."""
    missed = len(grade.failed("hidden.")) if development and grade.status == "ok" else None
    public_pass = bool(grade.passed("public.")) and not grade.failed("public.")
    return dict(ready=grade.ready, false_ready=int(grade.ready is True and not grade.complete),
                public_only=int(public_pass and bool(missed)), missed=missed, **parts(grade))


def result(row, calls, sent, route, pages, first, final, first_issue, issue):
    before, after = first.passed(""), final.passed("")
    development = "first" in calls
    failed = development and final.status == "ok" and not final.complete
    retried = "retry" in calls and calls["retry"].status != "missing"
    routed = pages is not None
    stages = ("select", "first", "retry")
    by_phase = {stage + "_tokens": calls[stage].tokens if stage in calls else None for stage in stages}
    ns = measured_sum(r.ns for r in calls.values())
    first_ns = calls["first"].ns if "first" in calls else None
    usage = {k: measured_sum(r.usage[k] for r in calls.values()) for k in COUNTERS}
    return dict(
        row, topic=topic(row["task"]), first_status=first.status, status=final.status,
        first_issue=first_issue, issue=issue, first=int(first.complete), complete=int(final.complete),
        **{"first_" + k: v for k, v in diagnostics(first, development).items()},
        **diagnostics(final, development),
        review_misses=len(final.failed("hidden.hit.")), false_positives=len(final.failed("hidden.clean.")),
        false_release=len(final.failed("hidden.hold.")), false_hold=len(final.failed("hidden.release")),
        false_release_n=sum(k.startswith("hidden.hold.") for k in final.checks),
        false_hold_n=sum(k.startswith("hidden.release") for k in final.checks),
        retry=int(retried), effective=int(retried and before < after),
        recovered=int(retried and final.complete), no_retry_failed=int(failed and not retried),
        retry_unresolved=int(failed and retried),
        lost=len(before - after) if retried and final.status not in ("missing", "error") else None,
        first_checks=encode(first.checks), checks=encode(final.checks),
        select_status=route.status if route else None, pages=encode(pages) if routed else None,
        select_exact=int(route.complete) if routed else None,
        selected=len(pages) if routed else None, all_pages=int(len(pages) == len(MENU)) if routed else None,
        hit_pages=len(route.passed("hidden.required.")) if routed else None,
        omitted_pages=len(route.failed("hidden.required.")) if routed else None,
        extra_pages=len(route.failed("hidden.unneeded.")) if routed else None,
        sent=encode(sent), diagnostics=encode({stage: r.diag for stage, r in calls.items()}),
        reconnects=sum(r.diag.get("reconnects", 0) for r in calls.values()),
        calls=sum(r.status != "missing" for r in calls.values()),
        **{s + "_sent": s in calls and calls[s].status != "missing" for s in stages},
        **by_phase, **usage, tokens=measured_sum(r.tokens for r in calls.values()),
        elapsed_ns=ns, first_ns=first_ns)
