"""Grade anonymous papers and derive the same diagnostics live and during replay."""
from materials26 import PROBES, expected, suite
import guide_server24
import trials23
import trials24
from materials24 import category
from paper import decode, encode
from grading26 import assess, review_errors
from scoring import correction


def read_state(paper, reply, reads):
    if not paper.tools:
        return "not_offered"
    if reply.status == "missing":
        return "unissued"
    if reply.status == "error":
        return "unverified"
    return "read" if reads else "skipped"


def trial(book, row, paper, ask):
    task, arm = row["task"], row["arm"]
    calls, sent = {}, {}
    catalog = book.available(arm)

    def send(phase, material):
        reply, reads = ask(row, phase, material)
        if (reads and not material.tools) or not set(reads) <= book.offered(row).keys():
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
    for prefix, grade, response in (("first_", first, reply), ("", final, calls.get("retry", reply))):
        valid = "review" in task and grade.status == "ok"
        misses, extras = review_errors(task, decode(response.raw)["answer"]) if valid else (0, 0)
        data[prefix + "review_scored"] = int(valid)
        data[prefix + "review_misses"] = misses
        data[prefix + "false_positives"] = extras
    partial = getattr(reply, "partial", {})
    data.update(partial_input_tokens=partial.get("input_tokens"), partial_output_tokens=partial.get("output_tokens"),
                partial_tokens=partial.get("tokens"), suite="impact" if book.config["study"] == "impact" else suite(task),
                topic=category(task.split("-")[-1]) if task not in PROBES else "read",
                reader="none" if arm == "A" else "fixed" if row["mode"] == "fixed" else book.config["reader"],
                first_guide_bytes=paper.guide_bytes + len(extra.encode()) if observed else None,
                entry_bytes=entry_size, preload_bytes=paper.guide_bytes - entry_size,
                tool_bytes=len(extra.encode()) if observed else None, prompt_bytes=len(paper.text.encode()),
                tool_offered=paper.tools and data["first_sent"], read_calls=int(observed and bool(reads)),
                read_state=read_state(paper, reply, reads),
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
                    extra_pages=len(actual - available), all_pages=int(actual == catalog.keys() and bool(catalog)))
    return data
