"""Live and offline trials share one decision path and blind retry policy."""
from time import monotonic_ns

from materials24 import NEW, OLD, MENU, category, expected
from paper import decode, digest, encode
from scoring import Grade, correction
from r21 import publish
import grading23
import records23
import trials23
import guide_server24
import native24
import ollama24


def assess(task, reply):
    if task in OLD:
        return grading23.assess(task, reply.raw, reply.status)
    if reply.status != "ok":
        return Grade(reply.status, {}), ""
    if len(reply.raw) > 32768:
        return Grade("invalid", {}), "oversize"
    try:
        obj = decode(reply.raw)
    except (ValueError, RecursionError):
        return Grade("invalid", {}), "json"
    if not isinstance(obj, dict) or type(obj.get("ready")) is not bool:
        return Grade("invalid", {}), "fields"
    ready = obj["ready"]
    if obj.keys() != {"answer", "ready"} or not isinstance(obj["answer"], dict):
        return Grade("invalid", {}, ready), "fields"
    try:
        checks = NEW[task].check(task.removeprefix("new-"), obj["answer"])
    except (ValueError, RecursionError):
        return Grade("invalid", {}, ready), "fields_or_expression"
    return Grade("ok", checks, ready), ""


def read_log(arm, book, keys):
    if (type(keys) is not list or not all(type(k) is str and k in MENU for k in keys)
            or len(set(keys)) != len(keys)):
        raise ValueError("invalid guide reads")
    return [dict(key=k, sha256=digest(book.guides[arm, k].encode())) for k in keys]


def record(out, plan, book, row, phase, paper):
    cfg = plan["config"]
    if not paper.tools and cfg["host"] != "codex":
        return records23.record(out, plan, row, phase, paper), []
    reader = {"codex": native24, "ollama": ollama24}[cfg["host"]]
    started = monotonic_ns()
    pages = book.available(row["arm"]) if paper.tools else None
    raw, usage, status, diag, keys = reader.request(cfg, row["model"], paper.text, pages)
    receipt = dict(trial=row["id"], model=row["model"], phase=phase, plan=plan["fingerprint"],
                   paper=paper.metadata(), raw=raw, status=status, usage=usage, ns=monotonic_ns() - started,
                   diag=diag)
    if paper.tools:
        receipt["reads"] = read_log(row["arm"], book, keys)
    path = out / "receipts" / f'{row["id"]}.{phase}.json'
    if path.exists():
        raise ValueError("duplicate receipt")
    envelope = dict(record=receipt, sha256=digest(encode(receipt).encode()))
    publish(path, (encode(envelope) + "\n").encode())
    return records23.parse(records23.load(path), plan, row, phase, paper), keys


class Replay(records23.Replay):
    def __init__(self, out, plan, book):
        super().__init__(out, plan)
        self.book = book

    def read(self, row, phase, paper):
        if not paper.tools:
            return super().read(row, phase, paper), []
        key = row["id"]
        path = self.out / "receipts" / f"{key}.{phase}.json"
        if path not in self.unread:
            return records23.unknown("missing"), []
        if key not in self.issued:
            raise ValueError("unissued response")
        self.unread.remove(path)
        saved = records23.load(path)
        reply = records23.parse(saved, self.plan, row, phase, paper)
        reads = saved["record"]["reads"]
        keys = [r["key"] for r in reads]
        if reads != read_log(row["arm"], self.book, keys):
            raise ValueError("changed guide digest")
        return reply, keys


def trial(book, row, paper, ask):
    task, arm = row["task"], row["arm"]
    calls, sent = {}, {}

    def send(phase, material):
        reply, reads = ask(row, phase, material)
        calls[phase] = reply
        if reply.status != "missing":
            sent[phase] = dict(material.metadata(), reads=read_log(arm, book, reads))
        return reply, reads

    reply, reads = send("first", paper)
    first, issue = assess(task, reply)
    final, last_issue = first, issue
    if book.config["retry"]:
        feedback = correction(paper.text, reply.raw, first)
        if feedback:
            retry = book.followup(row, paper, reads, feedback)
            more, _ = send("retry", retry)
            final, last_issue = assess(task, more)

    stats = trials23.result({k: v for k, v in row.items() if k != "paper"}, calls, sent,
                            None, None, first, final, issue, last_issue)
    stats["topic"] = category(task)
    stats["suite"] = "retest" if task in OLD else "full"
    stats["reader"] = ("none" if arm == "A" else "fixed" if row["mode"] == "fixed"
                       else book.config["reader"])
    chosen = [*paper.pages, *reads]
    observed = reply.status not in ("error", "missing")
    extra = guide_server24.content(reads, book.available(arm))[0]["text"] if reads else ""
    stats["first_guide_bytes"] = paper.guide_bytes + len(extra.encode()) if observed else None
    stats["read_calls"] = int(bool(reads))
    # An unobserved selection or an unguided control has no diagnostic denominator.
    if arm != "A" and observed:
        wanted, actual = set(expected(task)), set(chosen)
        stats.update(pages=encode(chosen), select_exact=int(actual == wanted), selected=len(actual),
                     hit_pages=len(wanted & actual), omitted_pages=len(wanted - actual),
                     extra_pages=len(actual - wanted), all_pages=int(actual == set(MENU)))
    return stats
