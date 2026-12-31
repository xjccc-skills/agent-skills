"""Project one native turn onto a closed vocabulary. Only the answer is private text."""
from collections import Counter
import re

import bootstrap31
import host23
import hosts
from paper import decode
from r21 import diagnostic


# Preserve unknown suffixes as a separate class. Never export their text or accept a prefix match.
_RETRY = re.compile(r"Reconnecting(\.\.\.|…) ([1-9][0-9]{0,8})/([1-9][0-9]{0,8})(?![0-9])(.*)", re.DOTALL)
_FALLBACK = "Falling back from WebSockets to HTTPS transport. "
_LEGACY = "codex-cli 0.172.0-alpha.2"
_PHASES = ("commentary", "final_answer", "other")
_ROLES = ("agent_message", "reasoning", "error", "tool", "other")
_STATUSES = ("completed", "in_progress", "incomplete", "cancelled", "failed", "other")
_FLAGS = {"tool_calls", "error", "incomplete_details", "extra", "invalid_json", "malformed"}
_NOTICES = ("retry", "timeout", "unknown_retry", "unknown_error")
_WARNINGS = ("https_timeout", "unknown_fallback", "unknown_warning")
_SEVERITIES = ("warning", "error", "other", "absent")


def _alias(table, value):
    """An ordinal within this stream enables equality checks without storing identifiers."""
    if not isinstance(value, str) or not value.strip():
        return 0
    return table.setdefault(value, len(table) + 1)


def _notice(message):
    match = _RETRY.fullmatch(message) if isinstance(message, str) else None
    if not match:
        return dict(notice="unknown_error", number=0, limit=0, ellipsis=False)
    cause = {"": "retry", " (request timed out)": "timeout"}.get(match[4], "unknown_retry")
    return dict(notice=cause, number=int(match[2]), limit=int(match[3]), ellipsis=match[1] == "…")


def _warning(item):
    message = item.get("message")
    kind = "unknown_warning"
    if isinstance(message, str) and message.startswith(_FALLBACK):
        kind = "https_timeout" if message == _FALLBACK + "request timed out" else "unknown_fallback"
    severity = item.get("severity")
    if severity not in ("warning", "error"):
        severity = "other" if "severity" in item else "absent"
    return dict(warning=kind, severity=severity)


def _usage(value):
    if not isinstance(value, dict):
        return None
    # An invalid value remains invalid through storage, even if its original type was text.
    return {k: n if n is None or type(n) is int and 0 <= n < 2**63 else -1
            for k, n in value.items() if k in hosts.COUNTERS}


def _metadata(event, source, aliases):
    for name in ("thread", "turn"):
        if name + "_id" in source:
            event[name] = _alias(aliases[name], source[name + "_id"])
    for record, field in ((source, "status"), (source.get("item", {}), "item_status"),
                          (source.get("turn", {}), "turn_status")):
        if not isinstance(record, dict):
            event["malformed"] = True
            continue
        if field != "status":
            for name in ("thread", "turn"):
                if name + "_id" in record:
                    event["nested_" + name] = _alias(aliases[name], record[name + "_id"])
        if field == "turn_status" and "id" in record:
            event["turn_ref"] = _alias(aliases["turn"], record["id"])
        if "phase" in record:
            phase = record["phase"]
            if phase not in _PHASES or phase != event.get("phase", phase):
                phase = "other"
            event["phase"] = phase
        if "status" in record:
            status = record["status"]
            event[field] = status if status in _STATUSES else "other"
        if record.get("type") in host23.TOOLS or record.get("tool_calls"):
            event["tool_calls"] = True
        for flag in ("error", "incomplete_details"):
            if record.get(flag) is not None:
                event[flag] = True
    if ("item" in source and event["type"] not in host23.ITEMS
            or "turn" in source and event["type"] not in ("turn.started", "turn.completed", "turn.failed")):
        event["malformed"] = True


def _consistent_status(event):
    allowed = ("completed",) if event["type"].endswith(".completed") else ("in_progress", "completed")
    return (not event.get("error") and not event.get("incomplete_details")
            and all(event.get(k, "completed") in allowed for k in ("status", "turn_status", "item_status")))


def _project(source, aliases):
    kind = source.get("type")
    event = dict(type=kind if kind in host23.EVENTS else "other")
    answer = None
    _metadata(event, source, aliases)
    metadata = {"type", "thread_id", "turn_id"}
    if kind == "error":
        event.update(_notice(source.get("message")))
        if source.keys() - metadata - {"message"}:
            event["extra"] = True
    elif kind in host23.ITEMS:
        item = source["item"] if isinstance(source.get("item"), dict) else {}
        role = item.get("type")
        if role in host23.TOOLS:
            role = "tool"
        event.update(role=role if role in _ROLES else "other", ref=_alias(aliases["item"], item.get("id")))
        if role == "error":
            event.update(_warning(item))
            if (source.keys() - metadata - {"item", "status"}
                    or item.keys() - {"type", "id", "message", "status", "severity"}):
                event["extra"] = True
        elif role == "agent_message" and kind == "item.completed":
            text = item.get("text")
            usable = isinstance(text, str) and _consistent_status(event) and not event.get("tool_calls")
            usable = usable and event.get("phase", "final_answer") == "final_answer"
            answer = text if usable else ""
            try:
                answer.encode("utf-8")
            except UnicodeEncodeError:
                answer = ""
            event["has_text"] = bool(answer.strip())
    elif kind == "turn.completed":
        event["usage"] = _usage(source.get("usage", {}))
    return event, answer


def capture(stdout: str, returncode: int, version: str) -> dict:
    """Keep evidence independent of policy. Version-specific conditions are applied on replay."""
    if not isinstance(stdout, str) or type(returncode) is not int or not isinstance(version, str):
        raise ValueError("invalid native process result")
    events, answer = [], ""
    aliases = dict(thread={}, turn={}, item={})
    for line in stdout.split("\n"):
        if not line.strip():
            continue
        try:
            source = decode(line)
        except (ValueError, RecursionError):
            events.append(dict(type="other", invalid_json=True))
            continue
        if not isinstance(source, dict):
            events.append(dict(type="other", malformed=True))
            continue
        event, text = _project(source, aliases)
        events.append(event)
        if text is not None:
            answer = text
    return dict(events=events, answer=answer, returncode=returncode)


def _valid_event(event):
    """Validate the exported vocabulary again at the private archive boundary."""
    if not isinstance(event, dict) or event.get("type") not in host23.EVENTS:
        return False
    kind = event["type"]
    required = {"type"}
    choices = dict(status=_STATUSES, item_status=_STATUSES, turn_status=_STATUSES, phase=_PHASES)
    numbers = {"thread", "turn", "nested_turn", "nested_thread", "turn_ref"}
    booleans = set()
    if kind == "error":
        required.update(("notice", "number", "limit", "ellipsis"))
        numbers.update(("number", "limit"))
        choices["notice"] = _NOTICES
        booleans.add("ellipsis")
    elif kind in host23.ITEMS:
        required.update(("role", "ref"))
        numbers.add("ref")
        choices["role"] = _ROLES
        if event.get("role") == "error":
            required.update(("warning", "severity"))
            choices.update(warning=_WARNINGS, severity=_SEVERITIES)
        elif kind == "item.completed" and event.get("role") == "agent_message":
            required.add("has_text")
            booleans.add("has_text")
    elif kind == "turn.completed":
        required.add("usage")
        if _usage(event.get("usage")) != event.get("usage"):
            return False
    keys = event.keys()
    allowed = required | numbers | choices.keys() | _FLAGS
    return (required <= keys <= allowed
            and all(event[k] in choices[k] for k in keys & choices.keys())
            and all(type(event[k]) is int and 0 <= event[k] < 10**9 for k in keys & numbers)
            and all(type(event[k]) is bool for k in booleans)
            and all(event[k] is True for k in keys & _FLAGS))


def _retries(events, version):
    errors = [i for i, event in enumerate(events) if event["type"] == "error"]
    warnings = [i for i, event in enumerate(events) if event.get("role") == "error"]
    if not errors:
        return "fallback_warning" if warnings else ""
    notices = [events[i] for i in errors]
    first = notices[0]
    if any(e["notice"] not in ("retry", "timeout") or e.get("extra") for e in notices):
        return "unknown_error"
    if (errors[-1] - errors[0] + 1 != len(errors)
            or any(e["notice"] != first["notice"] or e["limit"] != first["limit"]
                   or e["number"] != n or n > e["limit"] for n, e in enumerate(notices, first["number"]))):
        return "retry_sequence"
    if first["notice"] == "retry":
        if first["number"] != 1:
            return "retry_sequence"
        return "fallback_warning" if warnings else ""

    # A trace starting at 2 is only known in this complete timeout + HTTPS fallback preamble.
    if (errors[0] != 2 or first["number"] not in (1, 2) or first["limit"] != 5 or notices[-1]["number"] != 5
            or any(e["ellipsis"] != first["ellipsis"] for e in notices)):
        return "retry_sequence"
    if warnings != [errors[-1] + 1]:
        return "fallback_warning"
    warning = events[warnings[0]]
    if (warning["type"] != "item.completed" or warning["warning"] != "https_timeout" or warning.get("extra")
            or not (warning["severity"] == "warning"
                    or version == _LEGACY and warning["severity"] == "absent")):
        return "fallback_warning"
    return ""


def _check(events, code, answer, version, diag):
    counts = Counter(e["type"] for e in events)
    diag.update(events=dict(counts), terminal=host23._terminal(counts),
                reconnects=sum(e.get("notice") in ("retry", "timeout") for e in events),
                tool_activity=any(e.get("tool_calls") or e.get("role") == "tool" for e in events))
    if diag["tool_activity"]:
        return "tool_activity"
    if counts["turn.failed"]:
        return "turn_failed"
    if code:
        return "cli_exit"
    if any(e.get("invalid_json") for e in events):
        return "invalid_json"
    if counts["other"] or any(e.get("malformed") for e in events):
        return "unknown_event"
    if (len(events) < 3 or events[0]["type"] != "thread.started" or events[1]["type"] != "turn.started"
            or events[-1]["type"] != "turn.completed" or not events[0].get("thread")
            or any(counts[k] != 1 for k in ("thread.started", "turn.started", "turn.completed"))):
        return "turn_incomplete"
    if any(e.get(field, 1) != 1 for e in events for field in ("thread", "turn", "nested_turn", "nested_thread", "turn_ref")):
        return "turn_identity"
    for event in events:
        if not _consistent_status(event):
            return "message_incomplete" if event["type"] in host23.ITEMS else "turn_incomplete"

    return _retries(events, version) or _items(events, answer)


def _items(events, answer):
    opened, closed, phases = {}, set(), {}
    found = False
    for event in events[2:-1]:
        kind = event["type"]
        if kind == "error":
            found = False  # An earlier message cannot complete a later reconnect.
            continue
        ref, role = event["ref"], event["role"]
        if role == "other":
            return "item_or_tool"
        if (not ref or ref in closed or opened.get(ref, role) != role
                or kind == "item.started" and ref in opened or kind == "item.updated" and ref not in opened):
            return "item_identity"
        opened[ref] = role
        if "phase" in event:
            phase = event["phase"]
            if phase == "other" or phases.setdefault(ref, phase) != phase:
                return "message_phase"
        if kind == "item.completed":
            closed.add(ref)
            if role == "agent_message":
                if phases.get(ref) == "commentary":
                    found = False
                    continue
                if not event["has_text"]:
                    return "missing_text"
                found = True
    if not found or opened.keys() != closed:
        return "message_incomplete"
    if not answer.strip():
        return "missing_text"
    return ""


def replay(saved: dict, version: str) -> dict:
    """Re-evaluate one projection without trusting a saved grade or opening a connection."""
    diag = host23.diagnostics("incomplete")

    def reject(reason, category="turn_event"):
        diag["error"] = category
        return dict(status="error", raw="", usage={}, diag=diag, reason=reason)

    if (not isinstance(saved, dict) or saved.keys() != {"events", "answer", "returncode"}
            or not isinstance(version, str) or type(saved["returncode"]) is not int
            or not isinstance(saved["answer"], str) or not isinstance(saved["events"], list)
            or not all(_valid_event(e) for e in saved["events"])):
        return reject("invalid_record")
    try:
        saved["answer"].encode("utf-8")
    except UnicodeEncodeError:
        return reject("invalid_record")
    events = saved["events"]
    reason = _check(events, saved["returncode"], saved["answer"], version, diag)
    if reason:
        if reason in ("tool_activity", "item_identity"):
            return reject(reason, "item_or_tool")
        return reject(reason, reason if reason in host23.ERRORS else "turn_event")
    value = events[-1]["usage"]
    if value is None:
        return reject("usage_invalid", "usage_invalid")
    try:
        usage = hosts.counts(value)
    except ValueError as error:
        reason = "usage_inconsistent" if diagnostic(error) == "usage_inconsistent" else "usage_invalid"
        return reject(reason, reason)
    if diag["reconnects"] and (usage["input_tokens"] is None or usage["output_tokens"] is None):
        return reject("usage_incomplete", "usage_incomplete")
    return dict(status="ok", raw=saved["answer"], usage=usage, diag=diag, reason="")
