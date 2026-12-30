"""Replay R30 dispatches with the frozen historical grade and explicit failure attribution."""
import bootstrap30
import adapter30
from diagnostics30 import annotate
from paper import digest, encode
import records23
from tools30 import PROTOCOL, host_failed, parse, record
from trials24 import read_log
import trials28


class Replay(records23.Replay):
    def __init__(self, out, plan, book):
        super().__init__(out, plan)
        self.book = book

    def read(self, row, phase, paper):
        key = row["id"]
        path = self.out / "receipts" / f"{key}.{phase}.json"
        if path not in self.unread:
            return records23.unknown("missing"), []
        if path.is_symlink() or not path.is_file():
            raise ValueError("invalid receipt file")
        if key not in self.issued:
            raise ValueError("unissued response")
        self.unread.remove(path)
        saved = records23.load(path)
        reply = parse(saved, self.plan, row, phase, paper)
        logs = saved["record"].get("reads", [])
        keys = [item["key"] for item in logs]
        if logs != read_log(row["arm"], self.book, keys):
            raise ValueError("changed guide digest")
        return reply, keys


def _tool_outcome(data, reply, reads):
    event = getattr(reply, "event", data["read_state"])
    count = getattr(reply, "requests", int(bool(reads)))
    protocol = event in PROTOCOL
    if reply.status == "missing" or event == "host_error":
        count = None
    data.update(protocol_error=int(protocol), tool_event=event, tool_requests=count,
                arguments_valid=None if not count or event in ("truncated", "host_error") else int(not protocol),
                pages_delivered=None if event in ("continuation_failed", "requested", "host_error",
                                                  "unissued", "unverified") else len(reads),
                continuation_completed=int(event == "read") if reads else None)
    if protocol:
        # The original evidence still records an error. No extra attempt is earned.
        data.update(first_status="invalid", status="invalid", first_issue="tool_protocol", issue="tool_protocol",
                    first_compliant=0, compliant=0, read_state="protocol_error", host_error=None)
    elif reply.status == "truncated" and data["tool_offered"]:
        data["read_state"] = event
    data["failure_origin"] = {"missing": "missing", "error": "host", "invalid": "model",
                              "truncated": "budget"}.get(data["status"], "" if data["complete"] else "model")


def trial(book, row, paper, ask):
    calls = {}

    def observed(item, phase, material):
        calls[phase] = ask(item, phase, material)
        return calls[phase]

    data = trials28.trial(book, row, paper, observed)
    data.update(legacy_status=data["status"], first_legacy_status=data["first_status"])
    first, reads = calls["first"]
    _tool_outcome(data, first, reads)
    annotate(data, "first_", first)
    annotate(data, "", calls.get("retry", calls["first"])[0])
    if row["mode"] == "demand" and row["arm"] in ("V", "W"):
        data["level"] = book.choice(row).level
    # Schema and menu order affect the model even when the prompt strings match.
    if book.config.get("stage") == "format" and row["arm"] == "C":
        data["input_sha256"] = digest(encode([paper.text, adapter30._schema(row["task"])]).encode())
    elif paper.tools:
        data["input_sha256"] = digest(encode([paper.text, list(book.offered(row).items())]).encode())
    return data


def replay(folder, plan, book, papers):
    reader = Replay(folder, plan, book)
    rows = []
    for row in plan["trials"]:
        key = row["id"]
        issued = key in reader.issued
        if row["reuse_of"]:
            if issued:
                raise ValueError("reused material has its own dispatch")
            continue
        path = folder / "issued" / key
        if issued and (path.is_symlink() or not path.is_file()):
            raise ValueError("invalid dispatch marker")
        marker = path.read_bytes() if issued else b""
        data = trial(book, row, papers[key], reader.read)
        retry_due = bool(data["retry_reason"])
        if (marker not in (b"", b"retry\n") or (marker and not retry_due)
                or (not marker and data["retry_sent"])):
            raise ValueError("inconsistent retry dispatch")
        data.update(unissued=int(not issued),
                    first_unknown=int(issued and not data["first_sent"]),
                    retry_unknown=int(bool(marker) and not data["retry_sent"]),
                    retry_unissued=int(retry_due and not marker))
        if data["first_unknown"] and data["read_state"] == "unissued":
            data.update(read_state="unverified", tool_event="unverified")
        rows.append(data)
    reader.done()
    return rows
