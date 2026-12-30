"""Replay a private receipt offline. Keep transport, grading and metering independent."""
import bootstrap32
from evaluate import tokens
import hosts
import native31
from records23 import Reply
import transport31


def _replay(receipt, version):
    # Validate the closed vocabulary before exposing even a rejected event stream.
    if (not isinstance(receipt, dict) or receipt.keys() != {"ns", "failure", "saved"}
            or type(receipt["ns"]) is not int or receipt["ns"] < 0
            or receipt["failure"] not in native31.FAILURES):
        raise ValueError("回执结构无效")
    saved = receipt["saved"]
    result = transport31.replay(saved, version)
    if result["reason"] == "invalid_record" or receipt["failure"] and not saved["returncode"]:
        raise ValueError("事件证据无效")
    return result


def _terminal_usage(events):
    """One measured completion can survive a host error. Never sum ambiguous terminals."""
    completed = [e for e in events if e["type"] == "turn.completed"]
    identities = ("thread", "turn", "nested_thread", "nested_turn", "turn_ref")
    attributed = (sum(e["type"] == "thread.started" for e in events) == 1
                  and sum(e["type"] == "turn.started" for e in events) == 1
                  and events[0].get("thread") == 1
                  and all(e.get(k, 1) == 1 for e in events for k in identities))
    if attributed and len(completed) == 1 and completed[0]["usage"] is not None:
        try:
            return hosts.counts(completed[0]["usage"])
        except ValueError:
            pass  # Invalid bounds or inconsistent subtotals invalidate the measurement.
    return dict.fromkeys(hosts.COUNTERS)


def _mixed_fallback(saved, usage):
    """Only reached for R31 unknown_error, after exit, identity, status and tool checks."""
    events = saved["events"]
    # Between the two starts and the final warning/message/completion triplet,
    # only a single contiguous reconnect sequence may appear.
    notices = events[2:-3]
    if (not notices or notices[0].get("number") not in (1, 2)
            or any(e.get("extra") or e.get("phase", "final_answer") != "final_answer" for e in events)
            or not saved["answer"].strip()
            or None in usage.values()):
        return False
    for number, event in enumerate(notices, notices[0]["number"]):
        if (event.get("notice") not in ("timeout", "unknown_retry") or event["number"] != number
                or event["limit"] != 5 or event["ellipsis"] != notices[0]["ellipsis"]):
            return False
    if notices[-1]["number"] != 5 or not any(e["notice"] == "unknown_retry" for e in notices):
        return False
    warning, final = events[-3:-1]
    return (warning["type"] == "item.completed" and warning["role"] == "error"
            and warning["warning"] in ("https_timeout", "unknown_fallback") and warning["severity"] == "warning"
            and warning["ref"] == 1 and final["type"] == "item.completed" and final["ref"] == 2
            and final["role"] == "agent_message" and final.get("phase") == "final_answer"
            and final["has_text"])


def evaluate(trial, receipt, version):
    """Score one first answer with the frozen grader, preserving the original safe reason."""
    result = _replay(receipt, version)
    saved = receipt["saved"]
    events = saved["events"]
    reason = receipt["failure"] or result["reason"]
    usage = result["usage"] or _terminal_usage(events)
    transport = result["status"]
    if reason == "unknown_error" and _mixed_fallback(saved, usage):
        transport = "warning"
        reply = Reply(saved["answer"], "ok", usage, receipt["ns"], dict(result["diag"], error=None))
    else:
        reply = Reply(result["raw"], result["status"], result["usage"] or dict.fromkeys(hosts.COUNTERS),
                      receipt["ns"], result["diag"])

    row = trial.score(reply)
    notices = sum(e.get("notice") in ("retry", "timeout", "unknown_retry") for e in events)
    row.update(transport=transport, reason=reason, notice_count=notices, usage_tokens=tokens(usage),
               timeout_notices=sum(e.get("notice") == "timeout" for e in events),
               https_fallback=int(any(e.get("warning") in ("https_timeout", "unknown_fallback") for e in events)),
               usage_input=usage["input_tokens"], usage_output=usage["output_tokens"],
               usage_cached=usage["cached_input_tokens"], usage_reasoning=usage["reasoning_output_tokens"])
    safe = dict(id=trial.row["id"], events=events, returncode=saved["returncode"],
                ns=receipt["ns"], reason=reason)
    return row, safe
