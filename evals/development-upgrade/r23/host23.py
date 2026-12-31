"""One isolated host request, with a redacted record of observed CLI events."""
from collections import Counter
import re
import subprocess
import tempfile

import bootstrap23
import hosts
from paper import decode, encode
from r21 import diagnostic

ITEMS = ("item.started", "item.updated", "item.completed")
EVENTS = (*ITEMS, "thread.started", "turn.started", "turn.completed", "turn.failed", "error", "other")
TOOLS = ("command_execution", "mcp_tool_call", "web_search", "collab_tool_call",
         "dynamic_tool_call", "file_change")
ERRORS = ("turn_incomplete", "turn_event", "turn_failed", "item_or_tool", "message_incomplete",
          "missing_text", "usage_invalid", "usage_inconsistent", "usage_incomplete",
          "adapter_changed", "weights_changed", "local_incomplete", "local_invalid",
          "host_error", "timeout", "budget_invalid", "cli_exit")
RECONNECT = re.compile(r"Reconnecting(?:\.\.\.|…) ([1-9][0-9]*)/([1-9][0-9]*)")


def diagnostics(terminal="unobserved", error=None):
    return dict(error=error, reconnects=0, events={}, terminal=terminal, tool_activity=False)


def _terminal(events):
    if events.get("turn.failed"):
        return "failed"
    return "completed" if events.get("turn.completed") == 1 else "incomplete"


def validate_diag(diag, status):
    if (not isinstance(diag, dict) or diag.keys() != diagnostics().keys()
            or status not in ("ok", "truncated", "error")
            or type(diag["tool_activity"]) is not bool
            or diag["terminal"] not in ("unobserved", "incomplete", "completed", "failed")
            or (diag["error"] not in ERRORS if status == "error" else diag["error"] is not None)):
        raise ValueError("invalid host diagnostics")
    events, reconnects = diag["events"], diag["reconnects"]
    if (not isinstance(events, dict)
            or any(k not in EVENTS or type(n) is not int or n <= 0 for k, n in events.items())
            or type(reconnects) is not int or not 0 <= reconnects <= events.get("error", 0)
            or (events if diag["terminal"] == "unobserved" else diag["terminal"] != _terminal(events))
            or (diag["tool_activity"] and status != "error")):
        raise ValueError("invalid host event counters")
    if status != "error" and diag["terminal"] != "unobserved":
        if (status != "ok" or diag["terminal"] != "completed"
                or any(events.get(k) != 1 for k in ("thread.started", "turn.started", "turn.completed"))
                or not events.get("item.completed") or events.get("turn.failed") or events.get("other")
                or events.get("error", 0) != reconnects):
            raise ValueError("unverified completed turn")


class Rejected(ValueError):
    """Only internal, fixed diagnostic codes may be recorded."""


def _retry_limit(event, number, limit):
    # Accept only consecutive, explicitly numbered notifications, never generic errors.
    message = event.get("message")
    match = RECONNECT.fullmatch(message) if isinstance(message, str) else None
    if (not match or event.keys() - {"type", "message", "thread_id", "turn_id"}
            or match[1] != str(number) or limit not in (None, match[2])):
        return None
    try:
        return match[2] if number <= int(match[2]) else None
    except ValueError:  # Too large to parse. Keep scanning for tool events.
        return None


def _events(raw, diag):
    # Inspect the entire stream even if an earlier error disqualifies the answer.
    events = []
    counts = Counter()
    limit = None
    for line in raw.split("\n"):
        if not line.strip():
            continue
        try:
            event = decode(line)
        except (ValueError, RecursionError):
            event = None
        kind = event.get("type") if isinstance(event, dict) else None
        counts[kind if kind in EVENTS else "other"] += 1
        if kind == "error":
            maximum = _retry_limit(event, diag["reconnects"] + 1, limit)
            if maximum:
                limit = maximum
                diag["reconnects"] += 1
        item = event.get("item") if isinstance(event, dict) else None
        if (kind in TOOLS or (isinstance(event, dict) and event.get("tool_calls"))
                or isinstance(item, dict) and (item.get("type") in TOOLS or item.get("tool_calls"))):
            diag["tool_activity"] = True
        events.append(event)
    diag["events"] = dict(counts)
    diag["terminal"] = _terminal(counts)
    if diag["tool_activity"]:
        raise Rejected("item_or_tool")
    if counts["turn.failed"]:
        raise Rejected("turn_failed")
    if counts["other"] or counts["error"] != diag["reconnects"]:
        raise Rejected("turn_event")
    return events


def _codex_cli(args, prompt, diag):
    # Capture redacted counters on a nonzero exit, never accepting its answer.
    with tempfile.TemporaryDirectory(prefix="trial-") as path:
        result = subprocess.run(args, cwd=path, input=prompt, capture_output=True,
                                encoding="utf-8", timeout=hosts.TIMEOUT)
    if result.returncode:
        _events(result.stdout, diag)
        raise Rejected("cli_exit")
    return result.stdout


def _check_completed(event, field, reason):
    # Older clients omit status. If present, both layers must agree with completion.
    for record in (event, event.get(field, {})):
        if (not isinstance(record, dict)
                or record.get("status", "completed") != "completed"
                or record.get("error") is not None or record.get("incomplete_details") is not None):
            raise Rejected(reason)


def _codex(raw, diag):
    events = _events(raw, diag)
    if (len(events) < 3 or events[0]["type"] != "thread.started" or events[1]["type"] != "turn.started"
            or events[-1]["type"] != "turn.completed" or not events[0].get("thread_id")):
        raise Rejected("turn_incomplete")
    if any(e.get("error") is not None for e in events):
        raise Rejected("turn_event")
    _check_completed(events[-1], "turn", "turn_incomplete")
    for field in ("thread_id", "turn_id"):
        ids = [e[field] for e in events if field in e]
        if any(not isinstance(i, str) or not i.strip() or i != ids[0] for i in ids):
            raise Rejected("turn_event")

    opened, closed = {}, set()
    final = None
    for event in events[2:-1]:
        kind = event["type"]
        if kind == "error":  # Already verified as a reconnect by _events.
            continue
        if kind not in ITEMS:
            raise Rejected("turn_event")
        item = event.get("item")
        if not isinstance(item, dict):
            raise Rejected("item_or_tool")
        if item.get("error") is not None:
            raise Rejected("message_incomplete")
        key, role = item.get("id"), item.get("type")
        if (not isinstance(key, str) or not key or role not in ("agent_message", "reasoning")
                or key in closed or opened.get(key, role) != role or (kind == "item.started" and key in opened)):
            raise Rejected("item_or_tool")
        opened[key] = role
        if kind == "item.completed":
            _check_completed(event, "item", "message_incomplete")
            closed.add(key)
            if role == "agent_message":
                final = item.get("text")
                if not isinstance(final, str):
                    raise Rejected("missing_text")
    if final is None or opened.keys() != closed:
        raise Rejected("message_incomplete")
    usage = hosts.counts(events[-1].get("usage", {}))
    if diag["reconnects"] and (usage["input_tokens"] is None or usage["output_tokens"] is None):
        raise Rejected("usage_incomplete")
    return final, usage, "ok"


def verify_ollama_weight(config, model):
    digest = config["environment"]["digests"][model]
    if not re.fullmatch("[a-f0-9]{64}", digest) or "cloud" in model.lower():
        raise Rejected("weights_changed")
    models = [m for m in hosts.api("tags")["models"] if m["name"] == model]
    if len(models) != 1 or not hosts.local_weight(models[0]) or models[0]["digest"] != digest:
        raise Rejected("weights_changed")


def ollama_chat(model, messages, remaining, tool=None):
    body = dict(model=model, messages=messages, stream=False, keep_alive=0,
                options=dict(temperature=0, num_ctx=16384, num_predict=remaining))
    if tool is not None:
        body["tools"] = [tool]
    result = hosts.api("chat", body)
    if result.get("model") != model or result.get("done") is not True or "error" in result:
        raise Rejected("local_incomplete")
    _check_completed(result, "message", "local_incomplete")
    message = result.get("message")
    # Older plain chat replies can omit the role. Tool history must be explicit.
    default_role = "assistant" if tool is None and len(messages) == 1 else None
    if (type(message) is not dict or message.get("role", default_role) != "assistant"
            or type(message.get("content")) is not str or type(message.get("thinking", "")) is not str
            or type(message.get("tool_calls", [])) is not list):
        raise Rejected("local_invalid")
    message["content"].encode("utf-8")
    usage = hosts.counts(dict(input_tokens=result.get("prompt_eval_count"), output_tokens=result.get("eval_count")))
    if usage["output_tokens"] is not None and usage["output_tokens"] > remaining:
        raise Rejected("budget_invalid")
    return message, usage, "ok" if result.get("done_reason") == "stop" else "truncated"


def _ollama(config, model, prompt, diag):
    limit = config["max_output"]
    if type(limit) is not int or not 0 < limit < 16384:
        raise Rejected("budget_invalid")
    verify_ollama_weight(config, model)
    message, usage, status = ollama_chat(model, [dict(role="user", content=prompt)], limit)
    if message.get("tool_calls"):
        diag["tool_activity"] = True
        raise Rejected("item_or_tool")
    return message["content"], usage, status


def request(config, model, prompt):
    host = config["host"]
    diag = diagnostics("incomplete" if host == "codex" else "unobserved")
    try:
        if host == "codex":
            args = ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config",
                    "-c", "project_doc_max_bytes=0", "--skip-git-repo-check", "--sandbox", "read-only",
                    "--model", model]
            if config.get("effort"):
                args.extend(["-c", "model_reasoning_effort=" + encode(config["effort"])])
            raw, usage, status = _codex(_codex_cli([*args, "-"], prompt, diag), diag)
        elif host == "ollama":
            raw, usage, status = _ollama(config, model, prompt, diag)
        else:
            raw, usage, status = hosts.request(config, model, prompt)
        if not isinstance(raw, str):
            raise Rejected("missing_text")
        raw.encode("utf-8")
        return raw, usage, status, diag
    except Rejected as exc:
        diag["error"] = str(exc)
    except subprocess.TimeoutExpired:
        diag["error"] = "timeout"
    except (ValueError, RuntimeError, OSError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as exc:
        code = diagnostic(exc)
        diag["error"] = code if code in ERRORS else "host_error"
    return "", {}, "error", diag
