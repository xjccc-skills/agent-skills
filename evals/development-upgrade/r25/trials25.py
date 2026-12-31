"""Grade anonymous papers and derive the same diagnostics live and during replay."""
from materials25 import NEW, PROBES, expected, suite
import guide_server24
import trials23
import trials24
from materials24 import category
from paper import decode, encode
from scoring import Grade, correction


def assess(task, reply, book, reads):
    if task not in NEW and task not in PROBES:
        return trials24.assess(task, reply)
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


def trial(book, row, paper, ask):
    task, arm = row["task"], row["arm"]
    calls, sent = {}, {}
    catalog = book.available(arm)

    def send(phase, material):
        reply, reads = ask(row, phase, material)
        if (reads and not material.tools) or not set(reads) <= catalog.keys():
            raise ValueError("unexpected page for this arm")
        calls[phase] = reply
        if reply.status != "missing":
            sent[phase] = dict(material.metadata(), reads=trials24.read_log(arm, book, reads))
        return reply, reads

    reply, reads = send("first", paper)
    first, issue = assess(task, reply, book, reads)
    final, last_issue = first, issue
    if book.config["retry"]:
        feedback = correction(paper.text, reply.raw, first)
        if feedback:
            retry, _ = send("retry", book.followup(row, paper, reads, feedback))
            final, last_issue = assess(task, retry, book, [])

    data = trials23.result({k: v for k, v in row.items() if k != "paper"}, calls, sent,
                           None, None, first, final, issue, last_issue)
    chosen = [*paper.pages, *reads]
    observed = reply.status not in ("error", "missing")
    extra = guide_server24.content(reads, catalog)[0]["text"] if reads else ""
    entry_size = len("\n\n".join(book.guides[arm, k] for k in paper.entries).encode())
    wanted = set(expected(task))
    available = wanted & catalog.keys()
    data.update(suite="impact" if book.config["study"] == "impact" else suite(task), topic=category(task.removeprefix("plus-")) if task not in PROBES else "read",
                reader="none" if arm == "A" else "fixed" if row["mode"] == "fixed" else book.config["reader"],
                first_guide_bytes=paper.guide_bytes + len(extra.encode()) if observed else None,
                entry_bytes=entry_size, preload_bytes=paper.guide_bytes - entry_size,
                tool_bytes=len(extra.encode()) if observed else None, prompt_bytes=len(paper.text.encode()),
                tool_offered=paper.tools, read_calls=int(bool(reads)),
                read_state=("unverified" if not observed else "read" if reads else "skipped")
                if paper.tools else "not_offered",
                requested_pages=encode(sorted(wanted)), removed_targets=encode(sorted(wanted - available)),
                first_failures=encode(first.failed("")), last_failures=encode(final.failed("")),
                retry_reason=("format" if first.status == "invalid" else "public") if "retry" in calls else "",
                host_error=reply.diag.get("error"), retry_error=calls["retry"].diag.get("error") if "retry" in calls else None)
    for phase in ("first", "retry"):
        for key in ("input_tokens", "output_tokens"):
            data[phase + "_" + key] = calls[phase].usage.get(key) if phase in calls else None
    if arm != "A" and observed:
        actual = set(chosen)
        data.update(pages=encode(chosen), select_exact=int(actual == available), selected=len(actual),
                    hit_pages=len(available & actual), omitted_pages=len(available - actual),
                    extra_pages=len(actual - available), all_pages=int(actual == catalog.keys()))
    return data
