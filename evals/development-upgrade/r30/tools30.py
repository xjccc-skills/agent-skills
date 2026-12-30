"""Keep tool protocol failures distinct from host faults. Never persist tool payloads."""
from contextlib import nullcontext
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic_ns

import bootstrap30
import adapter30
import guide_server24 as guides
import host23
import hosts
import native24
import ollama24
from paper import decode, digest, encode
from r21 import diagnostic, publish
import receipts26
import records23
from scoring import measured_sum
import transport28
from trials24 import read_log

PROTOCOL = {"multiple_calls", "invalid_arguments", "empty_selection", "duplicate_page",
            "outside_menu", "wrong_tool", "continuation_call"}


@dataclass(frozen=True)
class ToolReply(receipts26.PartialReply):
    event: str
    requests: int


def host_failed(reply):
    return reply.status in ("missing", "error") and getattr(reply, "event", "") not in PROTOCOL


def _reason(arguments, pages):
    keys = arguments.get("pages") if type(arguments) is dict else None
    if (type(keys) is not list or arguments.keys() != {"pages"}
            or any(type(k) is not str for k in keys)):
        return "invalid_arguments"
    if not keys:
        return "empty_selection"
    if len(set(keys)) != len(keys):
        return "duplicate_page"
    if not set(keys) <= pages.keys():
        return "outside_menu"
    return None


def _reject(trace, reason, count, usage):
    trace.update(event=reason, requests=count, protocol_usage=usage)
    raise host23.Rejected("item_or_tool")


def _ollama(cfg, model, prompt, pages, trace, reads, observed):
    limit = cfg["max_output"]
    messages = [dict(role="user", content=prompt)]
    tool = ollama24._tool(pages) if pages else None
    message, usage, status = host23.ollama_chat(model, messages, limit, tool)
    observed.append(usage)
    calls = message.get("tool_calls", [])
    trace["requests"] = len(calls)
    if calls and not pages:
        raise host23.Rejected("item_or_tool")
    if status != "ok" or not calls:
        return message["content"], usage, status
    if len(calls) > 1:
        _reject(trace, "multiple_calls", len(calls), usage)
    fn = calls[0].get("function") if isinstance(calls[0], dict) else None
    if not isinstance(fn, dict):
        raise host23.Rejected("local_invalid")
    reason = "wrong_tool" if fn.get("name") != guides.TOOL else _reason(fn.get("arguments"), pages)
    if reason:
        _reject(trace, reason, 1, usage)
    selected = ollama24._requested(calls, pages)
    trace["event"] = "requested"
    if usage["output_tokens"] is None:
        raise host23.Rejected("usage_incomplete")
    remaining = limit - usage["output_tokens"]
    if not remaining:
        trace["event"] = "budget_exhausted"
        return "", usage, "truncated"

    assistant = {k: message[k] for k in ("role", "content", "thinking", "tool_calls") if k in message}
    result = dict(role="tool", tool_name=guides.TOOL, content=guides.content(selected, pages)[0]["text"])
    if "id" in calls[0]:
        result["tool_call_id"] = calls[0]["id"]
    adapter30.verify(cfg, model)
    reads.extend(selected)
    trace["event"] = "continuation_failed"
    final, more, status = host23.ollama_chat(model, [*messages, assistant, result], remaining)
    observed.append(more)
    total = hosts.counts({k: measured_sum((usage[k], more[k])) for k in hosts.COUNTERS})
    if final.get("tool_calls"):
        _reject(trace, "continuation_call", 1 + len(final["tool_calls"]), total)
    return final["content"], total, status


def _codex_rejection(raw, log, version, pages, trace, reads, diag):
    """Only attribute a rejected call when journal and completed turn confirm it."""
    events = [decode(s) for s in raw.split("\n") if s.strip()]
    calls, ordinary = [], []
    for field in ("thread_id", "turn_id"):
        ids = [e[field] for e in events if field in e]
        if any(not isinstance(i, str) or not i.strip() or i != ids[0] for i in ids):
            raise host23.Rejected("turn_event")
    for index, event in enumerate(events):
        item = event.get("item")
        if isinstance(item, dict) and item.get("type") == "mcp_tool_call":
            if (not 2 <= index < len(events) - 1 or item.get("server") != "guides"
                    or item.get("tool") != guides.TOOL or event.get("tool_calls") or item.get("tool_calls")):
                raise host23.Rejected("item_or_tool")
            calls.append(index)
        else:
            ordinary.append(event)
    if not calls or len(calls) != 2 * len(log):
        raise host23.Rejected("item_or_tool")

    selected = []
    for offset, entry in enumerate(log):
        a, b = calls[2 * offset:2 * offset + 2]
        start, end = events[a]["item"], events[b]["item"]
        if (events[a].get("type") != "item.started" or events[b].get("type") != "item.completed"
                or not isinstance(start.get("id"), str) or not start["id"]
                or start["id"] != end.get("id") or start.get("arguments") != end.get("arguments")):
            raise host23.Rejected("item_or_tool")
        args = start.get("arguments")
        reason = _reason(args, pages)
        if entry is not None:
            if offset or reason or entry != args["pages"]:
                raise host23.Rejected("item_or_tool")
            native24._verify_call(events, [a, b], pages, entry)
            selected = entry
        elif (not reason and not selected) or (end.get("error") is None and end.get("status") != "failed"):
            raise host23.Rejected("item_or_tool")
    clean = "\n".join(encode(e) for e in ordinary)
    _, usage, _ = transport28.parse(clean, version, None, [], diag)
    reads.extend(selected)
    _reject(trace, "multiple_calls" if len(log) > 1 else reason, len(log), usage)


def _codex(cfg, model, prompt, pages, trace, reads, diag):
    env = cfg["environment"]
    if env.get("provider") != transport28.PROVIDER or model not in cfg["models"]:
        raise ValueError("unexpected provider or model")
    with (TemporaryDirectory(prefix="guides-") if pages else nullcontext()) as tmp:
        root = Path(tmp) if tmp else None
        if root:
            (root / "pages.json").write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
        args = native24._command(cfg, model, root)
        args[-1:-1] = ["-c", transport28.PROVIDER]
        raw = adapter30.codex_cli(args, prompt, diag, cfg, model)
        selected = []
        if root:
            log = root / "reads.jsonl"
            if not log.is_file() or log.is_symlink():
                raise host23.Rejected("item_or_tool")
            entries = [decode(s) for s in log.read_text(encoding="utf-8").splitlines()]
            if entries and entries[0] == [] and None in entries[1:]:
                _codex_rejection(raw, entries[1:], env["version"], pages, trace, reads, diag)
            selected = native24._journal(root, pages)
            if selected:
                trace.update(event="requested", requests=1)
        result = transport28.parse(raw, env["version"], pages, selected, diag)
        result[0].encode("utf-8")
        reads.extend(selected)
        return result


def _request(cfg, model, prompt, pages, trace, reads, observed):
    codex = cfg["host"] == "codex"
    diag = host23.diagnostics("incomplete" if codex else "unobserved")
    try:
        if codex:
            result = _codex(cfg, model, prompt, pages, trace, reads, diag)
        else:
            result = _ollama(cfg, model, prompt, pages, trace, reads, observed)
        raw, usage, status = result
        if status == "truncated":
            if trace["event"] != "budget_exhausted":
                trace["event"] = "continuation_truncated" if reads else "truncated"
        else:
            trace["event"] = "read" if reads else "skipped"
        return raw, usage, status, diag
    except adapter30.Unavailable:
        trace["unavailable"] = True
        diag["error"] = "turn_failed" if codex else "weights_changed"
    except host23.Rejected as exc:
        diag["error"] = str(exc)
        diag["tool_activity"] |= str(exc) == "item_or_tool"
    except subprocess.TimeoutExpired:
        diag["error"] = "timeout"
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, AttributeError,
            RecursionError, subprocess.SubprocessError) as exc:
        code = diagnostic(exc)
        diag["error"] = code if code in host23.ERRORS else "host_error"
    return "", {}, "error", diag


def parse(saved, plan, row, phase, paper):
    reply = receipts26.parse(saved, plan, row, phase, paper)
    data = saved["record"]
    trace = data.get("tool")
    if not paper.tools:
        if trace is not None or "reads" in data:
            raise ValueError("unexpected tool evidence")
        return reply
    if not isinstance(trace, dict) or not isinstance(trace.get("event"), str):
        raise ValueError("missing tool evidence")
    event, count = trace["event"], trace["requests"]
    keys, usage = data["reads"], reply.usage
    if phase != "first" or type(count) is not int or count < 0:
        raise ValueError("invalid tool request count")
    if event in PROTOCOL:
        usage = hosts.counts(trace["protocol_usage"])
        if "partial_usage" in data:
            measured = {k: measured_sum(x[k] for x in data["partial_usage"]) for k in hosts.COUNTERS}
            if measured != usage or None not in (usage["input_tokens"], usage["output_tokens"]):
                raise ValueError("invalid partial protocol usage")
        if (reply.status != "error" or reply.diag["error"] != "item_or_tool"
                or not reply.diag["tool_activity"] or usage != trace["protocol_usage"]
                or count < 1 or (count > 1) != (event in ("multiple_calls", "continuation_call"))
                or (keys and count < 2)
                or (plan["config"]["host"] == "codex" and reply.diag["terminal"] != "completed")
                or (plan["config"]["host"] == "ollama"
                    and (usage["output_tokens"] or 0) > plan["config"]["max_output"])):
            raise ValueError("invalid protocol evidence")
    else:
        allowed = {"ok": {"read", "skipped"}, "error": {"host_error", "requested", "continuation_failed"},
                   "truncated": {"budget_exhausted", "truncated", "continuation_truncated"}}
        if (event not in allowed[reply.status] or "protocol_usage" in trace
                or bool(keys) != (event in ("read", "continuation_truncated", "continuation_failed"))
                or (event == "skipped" and count)
                or (event not in ("truncated", "host_error", "skipped") and count != 1)):
            raise ValueError("inconsistent tool evidence")
    partial = getattr(reply, "partial", {})
    if None in (usage["input_tokens"], usage["output_tokens"]):
        columns = partial or usage
        partial = {k: columns[k] for k in ("input_tokens", "output_tokens")}
        partial["tokens"] = measured_sum(v for v in partial.values() if v is not None)
    return ToolReply(reply.raw, reply.status, usage, reply.ns, reply.diag, partial, event, count)


def record(out, plan, book, row, phase, paper):
    path = out / "receipts" / f'{row["id"]}.{phase}.json'
    if path.exists():
        raise ValueError("duplicate receipt")
    cfg = dict(plan["config"], task=row["task"], arm=row["arm"])
    if cfg["host"] not in ("codex", "ollama"):
        raise ValueError("unknown R30 host")

    start = monotonic_ns()
    trace, reads, observed = dict(event="host_error", requests=0), [], []
    pages = book.offered(row) if paper.tools else None
    raw, usage, status, diag = _request(cfg, row["model"], paper.text, pages, trace, reads, observed)
    data = dict(trial=row["id"], model=row["model"], phase=phase, plan=plan["fingerprint"],
                paper=paper.metadata(), raw=raw, status=status, usage=usage,
                ns=monotonic_ns() - start, diag=diag)
    if trace.pop("unavailable", False):
        data["model_unavailable"] = True
    if paper.tools:
        data.update(reads=read_log(row["arm"], book, reads), tool=trace)
        meter = trace.get("protocol_usage", usage)
        if observed and None in (meter.get("input_tokens"), meter.get("output_tokens")):
            data["partial_usage"] = observed
    envelope = dict(record=data, sha256=digest(encode(data).encode()))
    publish(path, (encode(envelope) + "\n").encode())
    reply = parse(records23.load(path), plan, row, phase, paper)
    if data.get("model_unavailable"):
        raise adapter30.Unavailable("account cannot use this model")
    return reply, reads
