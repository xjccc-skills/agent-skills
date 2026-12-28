"""One ephemeral Codex turn with a private, auditable read_guides server."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import bootstrap24
import guide_server24 as server
import host23
from paper import decode, encode
from r21 import diagnostic


def _command(config, model, root):
    settings = {
        "project_doc_max_bytes": 0, "web_search": "disabled",
        "features.shell_tool": False, "features.multi_agent": False, "features.plugins": False,
    }
    if root is not None:
        program = root / "serve.py"
        program.write_bytes(Path(server.__file__).read_bytes())
        settings.update({
            "mcp_servers.guides.command": sys.executable,
            "mcp_servers.guides.args": ["-I", "-B", str(program)],
            "mcp_servers.guides.enabled_tools": [server.TOOL],
            "mcp_servers.guides.required": True,
        })
    if config.get("effort"):
        settings["model_reasoning_effort"] = config["effort"]
    args = ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config",
            "--skip-git-repo-check", "--sandbox", "read-only", "--model", model]
    for key, value in settings.items():
        args.extend(["-c", key + "=" + encode(value)])
    return [*args, "-"]


def _journal(root, pages):
    log = root / "reads.jsonl"
    if not log.is_file() or log.is_symlink():
        raise host23.Rejected("item_or_tool")
    rows = [decode(line) for line in log.read_text(encoding="utf-8").splitlines()]
    # An initialized tool list distinguishes zero reads from a missing server.
    if len(rows) not in (1, 2) or rows[0] != []:
        raise host23.Rejected("item_or_tool")
    if len(rows) == 1:
        return []
    try:
        return server.selection({"pages": rows[1]}, pages)
    except ValueError as error:
        raise host23.Rejected("item_or_tool") from error


def _verify_call(events, indices, pages, reads):
    if len(indices) != 2 or not reads:
        raise host23.Rejected("item_or_tool")
    start, end = indices
    if not 2 <= start < end < len(events) - 1:
        raise host23.Rejected("item_or_tool")
    for index in indices:
        event = events[index]
        item = event["item"]
        if (item.get("server") != "guides" or item.get("tool") != server.TOOL
                or item.get("arguments") != {"pages": reads} or event.get("tool_calls")
                or item.get("tool_calls") or event.get("error") is not None or item.get("error") is not None):
            raise host23.Rejected("item_or_tool")
    opened, closed = events[start]["item"], events[end]["item"]
    key = opened.get("id")
    if (not isinstance(key, str) or not key or key != closed.get("id")
            or events[start].get("type") != "item.started" or events[end].get("type") != "item.completed"
            or events[start].get("status", "in_progress") != "in_progress"
            or opened.get("status", "in_progress") != "in_progress" or opened.get("result") is not None):
        raise host23.Rejected("item_or_tool")
    host23._check_completed(events[end], "item", "item_or_tool")
    host23._check_completed(closed, "result", "item_or_tool")
    result = closed.get("result")
    if (not isinstance(result, dict)
            or any(result.get(k) is not None and result[k] is not False for k in ("isError", "is_error"))
            or result.get("structured_content") is not None
            or result.get("structuredContent") is not None
            or result.get("content") != server.content(reads, pages)):
        raise host23.Rejected("item_or_tool")
    for field in ("thread_id", "turn_id"):
        ids = [e[field] for e in events if field in e]
        if any(not isinstance(i, str) or not i.strip() or i != ids[0] for i in ids):
            raise host23.Rejected("turn_event")
    if (any(isinstance(e.get("item"), dict) and e["item"].get("id") == key
            for i, e in enumerate(events) if i not in indices)
            or not any(e.get("type") == "item.completed" and isinstance(e.get("item"), dict)
                       and e["item"].get("type") == "agent_message" for e in events[end + 1:])):
        raise host23.Rejected("item_or_tool")


def _verified_turn(raw, pages, reads, diag):
    """Remove only a complete, independently observed read. Keep other events for the strict parser."""
    events = [decode(line) for line in raw.split("\n") if line.strip()]
    if not all(isinstance(e, dict) for e in events):
        raise host23.Rejected("turn_event")
    indices = [i for i, event in enumerate(events)
               if isinstance(event.get("item"), dict) and event["item"].get("type") == "mcp_tool_call"]
    if reads or indices:
        diag["tool_activity"] = True
        _verify_call(events, indices, pages, reads)
        diag["tool_activity"] = False
    ordinary = [e for i, e in enumerate(events) if i not in indices]
    return host23._codex("\n".join(map(encode, ordinary)), diag)


def request(config, model, prompt, pages):
    """Retain only verified selections, never paths, tool text or host error strings."""
    if config.get("host") != "codex":
        raise ValueError("expected a Codex host")
    if pages is not None and (not isinstance(pages, dict) or not pages or not all(
            isinstance(k, str) and k and isinstance(v, str) and v for k, v in pages.items())):
        raise ValueError("expected a nonempty guide catalog")
    diag = host23.diagnostics("incomplete")
    try:
        if pages is None:
            raw = host23._codex_cli(_command(config, model, None), prompt, diag)
            answer, usage, status = host23._codex(raw, diag)
            reads = []
        else:
            with TemporaryDirectory(prefix="guides-") as tmp:
                root = Path(tmp)
                (root / "pages.json").write_text(encode(pages), encoding="utf-8")
                raw = host23._codex_cli(_command(config, model, root), prompt, diag)
                reads = _journal(root, pages)
            answer, usage, status = _verified_turn(raw, pages, reads, diag)
        answer.encode("utf-8")
        return answer, usage, status, diag, reads
    except host23.Rejected as exc:
        diag["error"] = str(exc)
        diag["tool_activity"] |= str(exc) == "item_or_tool"
    except subprocess.TimeoutExpired:
        diag["error"] = "timeout"
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, AttributeError, subprocess.SubprocessError) as exc:
        code = diagnostic(exc)
        diag["error"] = code if code in host23.ERRORS else "host_error"
    return "", {}, "error", diag, []
