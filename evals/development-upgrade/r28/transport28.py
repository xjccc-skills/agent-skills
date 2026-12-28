"""Accept one known WebSocket timeout sequence in a fully verified native turn."""
from contextlib import nullcontext
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import bootstrap28
import host23
import native24
from paper import decode, encode
from r21 import diagnostic

PROVIDER = 'model_provider="openai"'
_TIMEOUTS = [dict(type="error", message=f"Reconnecting... {n}/5 (request timed out)") for n in range(2, 6)]
_FALLBACK = "Falling back from WebSockets to HTTPS transport. request timed out"


def _transport(raw, version):
    """Isolate only the exact contiguous preamble. Leave all other errors to the strict parser."""
    if _FALLBACK not in raw:
        return raw, False
    events = [decode(line) for line in raw.split("\n") if line.strip()]
    index = 2 + len(_TIMEOUTS)  # immediately after thread.started, turn.started and the four notices
    if len(events) < index + 3 or events[2:index] != _TIMEOUTS or not all(isinstance(e, dict) for e in events):
        return raw, False
    item = events[index].get("item")
    if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"].strip():
        return raw, False
    warning = dict(id=item["id"], type="error", message=_FALLBACK, severity="warning")
    # The offline CLI fixture from this build omitted severity. Never infer it for a new build.
    if version == "codex-cli 0.172.0-alpha.2" and "severity" not in item:
        del warning["severity"]
    if events[index] != dict(type="item.completed", item=warning):
        return raw, False
    kept = events[:2] + events[index + 1:]
    if any(e.get("type") == "error" or (isinstance(e.get("item"), dict)
           and e["item"].get("id") == item["id"]) for e in kept):
        return raw, False
    return "\n".join(map(encode, kept)), True


def parse(raw, version, pages, reads, diag):
    stream, fallback = _transport(raw, version)
    try:
        if pages is None:
            result = host23._codex(stream, diag)
        else:
            result = native24._verified_turn(stream, pages, reads, diag)
    finally:
        # Keep observed event totals in native diagnostics without recording their raw text.
        if fallback and diag["events"]:
            diag["reconnects"] += len(_TIMEOUTS)
            diag["events"]["error"] = len(_TIMEOUTS)
            diag["events"]["item.completed"] = diag["events"].get("item.completed", 0) + 1
    answer, usage, status = result
    if fallback:
        if not answer.strip():
            raise host23.Rejected("missing_text")
        if usage["input_tokens"] is None or usage["output_tokens"] is None:
            raise host23.Rejected("usage_incomplete")
    return answer, usage, status


def request(config, model, prompt, pages):
    env = config["environment"]
    if config["host"] != "codex" or env.get("provider") != PROVIDER or model not in config["models"]:
        raise ValueError("unexpected Codex provider or model")
    if pages is not None and (not isinstance(pages, dict) or not pages or not all(
            isinstance(k, str) and k and isinstance(v, str) and v for k, v in pages.items())):
        raise ValueError("expected a nonempty guide catalog")
    diag = host23.diagnostics("incomplete")
    try:
        with (TemporaryDirectory(prefix="guides-") if pages else nullcontext()) as tmp:
            root = Path(tmp) if tmp else None
            if root:
                (root / "pages.json").write_text(encode(pages), encoding="utf-8")
            args = native24._command(config, model, root)
            args[-1:-1] = ["-c", PROVIDER]
            raw = host23._codex_cli(args, prompt, diag)
            reads = native24._journal(root, pages) if root else []
        answer, usage, status = parse(raw, env["version"], pages, reads, diag)
        answer.encode("utf-8")
        return answer, usage, status, diag, reads
    except host23.Rejected as exc:
        diag["error"] = str(exc)
        diag["tool_activity"] |= str(exc) == "item_or_tool"
    except subprocess.TimeoutExpired:
        diag["error"] = "timeout"
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, AttributeError,
            RecursionError, subprocess.SubprocessError) as exc:
        code = diagnostic(exc)
        diag["error"] = code if code in host23.ERRORS else "host_error"
    return "", {}, "error", diag, []
