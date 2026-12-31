"""Preserve verified usage from failed continuations without treating it as a bill."""
from dataclasses import dataclass
from time import monotonic_ns

import bootstrap26
from ollama24 import _requested, _tool
from paper import digest, encode
from r21 import diagnostic, publish
from scoring import measured_sum
from trials24 import read_log
import guide_server24 as guides
import host23
import hosts
import native24
import records23


@dataclass(frozen=True)
class PartialReply(records23.Reply):
    partial: dict


def _run(config, model, prompt, pages, reads, observed):
    limit = config["max_output"]
    if type(limit) is not int or not 0 < limit < 16384:
        raise host23.Rejected("budget_invalid")
    if (config.get("host") != "ollama" or type(pages) is not dict
            or not all(type(k) is str and k and type(v) is str and v for k, v in pages.items())):
        raise host23.Rejected("local_invalid")
    messages = [dict(role="user", content=prompt)]
    host23.verify_ollama_weight(config, model)
    first, usage, status = host23.ollama_chat(model, messages, limit, _tool(pages) if pages else None)
    observed.append(usage)
    calls = first.get("tool_calls")
    if not calls or status != "ok":
        return first["content"], usage, status

    selected = _requested(calls, pages)
    if usage["output_tokens"] is None:
        raise host23.Rejected("usage_incomplete")
    remaining = limit - usage["output_tokens"]
    if not remaining:
        return "", usage, "truncated"

    # Replay only the assistant message and the approved tool result. No second tool is offered.
    assistant = {k: first[k] for k in ("role", "content", "thinking", "tool_calls") if k in first}
    answer = dict(role="tool", tool_name=guides.TOOL, content=guides.content(selected, pages)[0]["text"])
    if "id" in calls[0]:
        answer["tool_call_id"] = calls[0]["id"]
    host23.verify_ollama_weight(config, model)
    reads.extend(selected)
    final, second, status = host23.ollama_chat(model, [*messages, assistant, answer], remaining)
    observed.append(second)
    if final.get("tool_calls"):
        raise host23.Rejected("item_or_tool")
    totals = hosts.counts({k: measured_sum((usage[k], second[k])) for k in hosts.COUNTERS})
    return final["content"], totals, status


def request(config, model, prompt, pages: dict[str, str]):
    reads, observed = [], []
    diag = host23.diagnostics()
    try:
        raw, usage, status = _run(config, model, prompt, pages, reads, observed)
        incomplete = usage["input_tokens"] is None or usage["output_tokens"] is None
        return raw, usage, status, diag, reads, observed if incomplete else []
    except host23.Rejected as exc:
        diag["error"] = str(exc)
        diag["tool_activity"] = str(exc) == "item_or_tool"
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError) as exc:
        code = diagnostic(exc)
        diag["error"] = code if code in host23.ERRORS else "host_error"
    return "", {}, "error", diag, reads, observed


def parse(saved, plan, row, phase, paper):
    reply = records23.parse(saved, plan, row, phase, paper)
    if "partial_usage" not in saved["record"]:
        return reply
    observed = saved["record"]["partial_usage"]
    cfg = plan["config"]
    if (cfg["host"] != "ollama" or phase != "first" or not paper.tools or reply.tokens is not None
            or type(observed) is not list or not 1 <= len(observed) <= 1 + bool(saved["record"]["reads"])):
        raise ValueError("unexpected partial usage")
    for item in observed:
        if type(item) is not dict or hosts.counts(item) != item:
            raise ValueError("invalid partial usage")
    if reply.status != "error":
        merged = {k: measured_sum(x[k] for x in observed) for k in hosts.COUNTERS}
        if merged != reply.usage or len(observed) != 1 + bool(saved["record"]["reads"]):
            raise ValueError("inconsistent partial usage")
    partial = {k: measured_sum(x[k] for x in observed if x[k] is not None)
               for k in ("input_tokens", "output_tokens")}
    if (partial["output_tokens"] or 0) > cfg["max_output"]:
        raise ValueError("partial usage over budget")
    partial["tokens"] = measured_sum(partial.values())
    return PartialReply(reply.raw, reply.status, reply.usage, reply.ns, reply.diag, partial)


def record(out, plan, book, row, phase, paper):
    cfg = plan["config"]
    if not paper.tools and cfg["host"] != "codex":
        return records23.record(out, plan, row, phase, paper), []
    started = monotonic_ns()
    pages = book.offered(row) if paper.tools else None
    observed = []
    if cfg["host"] == "ollama":
        raw, usage, status, diag, keys, observed = request(cfg, row["model"], paper.text, pages)
    else:
        raw, usage, status, diag, keys = native24.request(cfg, row["model"], paper.text, pages)
    receipt = dict(trial=row["id"], model=row["model"], phase=phase, plan=plan["fingerprint"],
                   paper=paper.metadata(), raw=raw, status=status, usage=usage, ns=monotonic_ns() - started,
                   diag=diag)
    if observed:
        receipt["partial_usage"] = observed
    if paper.tools:
        receipt["reads"] = read_log(row["arm"], book, keys)
    path = out / "receipts" / f'{row["id"]}.{phase}.json'
    if path.exists():
        raise ValueError("duplicate receipt")
    envelope = dict(record=receipt, sha256=digest(encode(receipt).encode()))
    publish(path, (encode(envelope) + "\n").encode())
    return parse(records23.load(path), plan, row, phase, paper), keys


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
        reply = parse(saved, self.plan, row, phase, paper)
        reads = saved["record"]["reads"]
        keys = [r["key"] for r in reads]
        if reads != read_log(row["arm"], self.book, keys):
            raise ValueError("changed guide digest")
        return reply, keys
