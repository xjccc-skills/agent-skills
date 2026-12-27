"""One local chat history, one optional read of a bounded set of guide texts."""
import re

import bootstrap24
import guide_server24 as guides
import host23
import hosts
from r21 import diagnostic
from scoring import measured_sum


def _tool(pages):
    spec = guides.schema(pages)
    return dict(type="function", function=dict(
        name=guides.TOOL, description=spec["description"], parameters=spec["inputSchema"]))


def _requested(calls, pages):
    if type(calls) is not list or len(calls) != 1 or type(calls[0]) is not dict:
        raise host23.Rejected("item_or_tool")
    call = calls[0]
    function = call.get("function")
    if (call.keys() - {"function", "id", "type"} or call.get("type", "function") != "function"
            or ("id" in call and (type(call["id"]) is not str or not call["id"]))
            or type(function) is not dict or function.keys() - {"name", "arguments", "index"}
            or function.get("name") != guides.TOOL or type(function.get("index", 0)) is not int
            or function.get("index", 0) != 0):
        raise host23.Rejected("item_or_tool")
    try:
        return guides.selection(function.get("arguments"), pages)
    except ValueError as exc:
        raise host23.Rejected("item_or_tool") from exc


def _verify_weight(config, model):
    digest = config["environment"]["digests"][model]
    if not re.fullmatch("[a-f0-9]{64}", digest) or "cloud" in model.lower():
        raise host23.Rejected("weights_changed")
    models = [m for m in hosts.api("tags")["models"] if m["name"] == model]
    if len(models) != 1 or not hosts.local_weight(models[0]) or models[0]["digest"] != digest:
        raise host23.Rejected("weights_changed")


def _chat(model, messages, remaining, pages=None):
    body = dict(model=model, messages=messages, stream=False, keep_alive=0,
                options=dict(temperature=0, num_ctx=16384, num_predict=remaining))
    if pages:
        body["tools"] = [_tool(pages)]
    result = hosts.api("chat", body)
    if result.get("model") != model or result.get("done") is not True or "error" in result:
        raise host23.Rejected("local_incomplete")
    host23._check_completed(result, "message", "local_incomplete")
    message = result.get("message")
    if (type(message) is not dict or message.get("role") != "assistant"
            or type(message.get("content")) is not str or type(message.get("thinking", "")) is not str
            or type(message.get("tool_calls", [])) is not list):
        raise host23.Rejected("local_invalid")
    message["content"].encode("utf-8")
    usage = hosts.counts(dict(input_tokens=result.get("prompt_eval_count"), output_tokens=result.get("eval_count")))
    if usage["output_tokens"] is not None and usage["output_tokens"] > remaining:
        raise host23.Rejected("budget_invalid")
    return message, usage, "ok" if result.get("done_reason") == "stop" else "truncated"


def _run(config, model, prompt, pages, reads):
    limit = config["max_output"]
    if type(limit) is not int or not 0 < limit < 16384:
        raise host23.Rejected("budget_invalid")
    if (config.get("host") != "ollama" or type(pages) is not dict
            or not all(type(k) is str and k and type(v) is str and v for k, v in pages.items())):
        raise host23.Rejected("local_invalid")
    messages = [dict(role="user", content=prompt)]
    _verify_weight(config, model)
    first, usage, status = _chat(model, messages, limit, pages)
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
    _verify_weight(config, model)
    reads.extend(selected)
    final, second, status = _chat(model, [*messages, assistant, answer], remaining)
    if final.get("tool_calls"):
        raise host23.Rejected("item_or_tool")
    totals = hosts.counts({k: measured_sum((usage[k], second[k])) for k in hosts.COUNTERS})
    return final["content"], totals, status


def request(config, model, prompt, pages: dict[str, str]):
    """Return an R23-compatible receipt plus page IDs sent with the continuation."""
    reads = []
    diag = host23.diagnostics()
    try:
        raw, usage, status = _run(config, model, prompt, pages, reads)
        return raw, usage, status, diag, reads
    except host23.Rejected as exc:
        diag["error"] = str(exc)
        diag["tool_activity"] = str(exc) == "item_or_tool"
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError) as exc:
        code = diagnostic(exc)
        diag["error"] = code if code in host23.ERRORS else "host_error"
    return "", {}, "error", diag, reads
