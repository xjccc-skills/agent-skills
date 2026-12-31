"""Local model clients for independent, single-turn design trials."""
import hashlib
import http.client
import json
import re
import subprocess
import tempfile
from contextlib import closing
from pathlib import Path


class _ToolActivity(ValueError):
    """The host reported a tool call or tool output, even if it also returned HTML."""


class _Incomplete(ValueError):
    """No complete answer was received for this turn."""


class _HostChanged(ValueError):
    """The selected program or model no longer matches the original plan."""


def diagnostic(exc: Exception) -> str:
    """Only fixed labels may enter receipts. Exceptions can contain transcript data."""
    if isinstance(exc, _ToolActivity):
        return "含工具调用事件，按规则排除"
    if isinstance(exc, _Incomplete):
        return "未收到完整答卷"
    if isinstance(exc, _HostChanged):
        return "本机模型或适配程序已变更"
    if isinstance(exc, (TimeoutError, subprocess.TimeoutExpired)):
        return "客户端请求超时"
    if isinstance(exc, OSError):
        return "本机服务或文件不可用"
    if isinstance(exc, (RuntimeError, subprocess.SubprocessError)):
        return "客户端或服务运行失败"
    if isinstance(exc, ValueError):
        return "回执格式或校验异常"
    return "未识别的客户端错误"


def _cli(args, prompt="", timeout=30):
    with tempfile.TemporaryDirectory(prefix="design-trial-") as directory:
        try:
            result = subprocess.run(args, cwd=directory, input=prompt.encode(),
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise TimeoutError("model client timed out") from None
        except OSError:
            raise RuntimeError("cannot start model client") from None
    if result.returncode:
        raise RuntimeError(f"model client exit {result.returncode}")
    return result.stdout.decode("utf-8")


def _object(value):
    if not isinstance(value, dict):
        raise ValueError("invalid model response")
    return value


def _models(payload):
    items = _object(payload).get("models")
    if not isinstance(items, list):
        raise ValueError("invalid model catalog")
    return [_object(item) for item in items]


def validate_model(name: str) -> str:
    """Allow registry paths and tags, excluding options, control characters and CSV formulas."""
    if not isinstance(name, str) or not re.fullmatch(r"\w[\w.:@+-]*(?:/\w[\w.:@+-]*)*", name):
        raise ValueError("invalid model name")
    return name


def _ollama(route, body=None, timeout=30):
    # Direct loopback only. Never forward a paper through a proxy or a redirect.
    with closing(http.client.HTTPConnection("127.0.0.1", 11434, timeout=timeout)) as client:
        try:
            data = None if body is None else json.dumps(body).encode()
            client.request("GET" if body is None else "POST", "/api/" + route,
                           body=data, headers={"Content-Type": "application/json"})
            with client.getresponse() as response:
                if response.status != 200:
                    raise RuntimeError(f"Ollama HTTP {response.status}")
                payload = _object(json.loads(response.read().decode("utf-8")))
        except http.client.HTTPException:
            raise RuntimeError("invalid Ollama HTTP response") from None
    if "error" in payload:
        raise RuntimeError("Ollama request failed")
    return payload


def _local(item):
    return (not item.get("remote_host") and not item.get("remote_model")
            and "cloud" not in str(item.get("model", "")).lower())


def _weights(timeout=30):
    weights = {}
    for item in _models(_ollama("tags", timeout=timeout)):
        name, digest = validate_model(item.get("name")), item.get("digest")
        if name in weights:
            raise ValueError("duplicate Ollama tag")
        if ("cloud" not in name.lower() and _local(item)
                and isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest)):
            weights[name] = digest
    return weights


def check_effort(selected, effort, levels):
    # Automatic mode delegates the choice to the client for each model.
    if effort == "auto":
        return
    # Older clients may omit the field. Only enforce a declared list.
    unsupported = [name for name in selected if name in levels and effort not in levels[name]]
    if unsupported:
        raise ValueError(f"以下型号不支持推理档位 {effort} · {', '.join(unsupported)}")


def _codex_catalog(*, vision=False, levels=None):
    # debug models cannot ignore config.toml. Its bundled roster avoids a custom
    # model_catalog_json that would not apply to the isolated exec session.
    version = _cli(["codex", "--version"]).strip()
    if not version or not version.isprintable():
        raise ValueError("invalid client version")
    raw = _cli(["codex", "debug", "models", "--bundled"])
    models = {}
    for item in _models(json.loads(raw)):
        if item.get("visibility") != "list" or item.get("supported_in_api") is not True:
            continue
        modes = item.get("input_modalities")
        if vision and not (isinstance(modes, list) and "text" in modes and "image" in modes):
            continue
        slug = validate_model(item.get("slug"))
        if slug in models:
            raise ValueError("duplicate Codex model")
        models[slug] = None
        if levels is not None and "supported_reasoning_levels" in item:
            choices = item["supported_reasoning_levels"]
            if not isinstance(choices, list):
                raise ValueError("invalid Codex reasoning levels")
            levels[slug] = {_object(option).get("effort") for option in choices}
    return version, models


def catalog(host: str, *, levels=None) -> tuple[str, dict[str, str | None]]:
    """List candidate models without inference or downloads."""
    if host == "codex":
        return _codex_catalog(levels=levels)
    models = {}
    if host == "ollama":
        version = _ollama("version").get("version")
        for name, digest in _weights().items():
            info = _ollama("show", {"model": name})
            capabilities = info.get("capabilities")
            if (_local(info) and isinstance(capabilities, list) and "completion" in capabilities
                    and _object(info.get("model_info", {})).get("general.architecture")):
                models[name] = digest
    else:
        raise ValueError("host has no model catalog")
    if not isinstance(version, str) or not version.strip() or not version.isprintable():
        raise ValueError("invalid client version")
    return version, models


def _answer(text, usage, status="ok"):
    if text is None:
        raise _Incomplete("missing answer text")
    if not isinstance(text, str):
        raise ValueError("invalid answer text")
    counts = {key: usage.get(key) for key in ("input_tokens", "output_tokens")}
    if any(n is not None and (type(n) is not int or not 0 <= n < 2**63) for n in counts.values()):
        raise ValueError("invalid token usage")
    return text, counts, status


def _reject_tools(event):
    # Unknown items remain ineligible, without calling every protocol change a tool.
    if (event.get("type") in ("command_execution", "mcp_tool_call", "dynamic_tool_call", "collab_tool_call",
                              "web_search", "file_change", "todo_list", "image_generation", "tool_call")
            or event.get("tool_calls") or event.get("function_call")):
        raise _ToolActivity("tool activity")


_CODE_MODE_NOTICES = tuple(
    "Code Mode is unavailable because code-mode host is disabled. "
    f"{action}; enable `features.code_mode_host` and install `codex-code-mode-host`."
    for action in ("Code mode will fail closed", "Falling back to direct tools")
)


def _distinct(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate Codex event field")
    return result


def _codex(raw):
    events = [_object(json.loads(line, object_pairs_hook=_distinct)) for line in raw.split("\n") if line.strip()]
    for event in events:
        _reject_tools(event)
        if "item" in event:
            _reject_tools(_object(event["item"]))
    if not events or events[-1].get("type") != "turn.completed":
        raise _Incomplete("unfinished Codex turn")
    if (len(events) < 3 or events[0].get("type") != "thread.started"
            or not isinstance(events[0].get("thread_id"), str) or not events[0]["thread_id"].strip()):
        raise ValueError("expected one Codex thread")
    answer = None
    pending, completed = {}, set()
    # Codex 0.178 adds severity=warning to this specific startup notice.
    # Both known shapes must match exactly, including the absence of extra fields.
    start = 1
    notice_id = events[1].get("item", {}).get("id")
    if (isinstance(notice_id, str) and notice_id.strip()
            and any(events[1] == dict(type="item.completed",
                                      item=dict(id=notice_id, type="error", message=notice, **fields))
                    for notice in _CODE_MODE_NOTICES for fields in ({}, {"severity": "warning"}))):
        completed.add(notice_id)
        start += 1
    if events[start].get("type") != "turn.started":
        raise ValueError("expected one completed Codex turn")
    for event in events[start + 1:-1]:
        if event.get("type") not in ("item.started", "item.updated", "item.completed"):
            raise ValueError("unexpected Codex event")
        item = _object(event.get("item"))
        key, kind = item.get("id"), item.get("type")
        if (not isinstance(key, str) or not key or kind not in ("agent_message", "reasoning")
                or key in completed or pending.get(key, kind) != kind):
            raise ValueError("invalid Codex item")
        if event["type"] == "item.completed":
            pending.pop(key, None)
            completed.add(key)
            if kind == "agent_message":
                answer = item.get("text")
        else:
            pending[key] = kind
    if pending:
        raise _Incomplete("unfinished Codex item")
    usage = events[-1].get("usage")
    return _answer(answer, {} if usage is None else _object(usage))


def _codex_request(model, prompt, timeout, effort, *, images=()):
    if effort is not None and (not isinstance(effort, str) or not effort.isalnum()):
        raise ValueError("invalid Codex reasoning effort")
    args = ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config",
            "--skip-git-repo-check", "--sandbox", "read-only", "--model", model,
            "-c", "project_doc_max_bytes=0", "-c", 'approval_policy="never"',
            "-c", "suppress_unstable_features_warning=true",
            "-c", 'web_search="disabled"', "-c", "features={shell_tool=false, unified_exec=false, "
            "apps=false, plugins=false, memories=false, hooks=false, multi_agent=false, multi_agent_v2=false, "
            "skill_search=false, skill_mcp_dependency_install=false, tool_suggest=false, sleep_tool=false, "
            "goals=false, unbounded_connection_retries=false, "
            "browser_use=false, computer_use=false, image_generation=false, view_image=false, "
            "code_mode=false, code_mode_only=false, code_mode_host=false, skip_host_skill_discovery=true}"]
    if effort not in (None, "auto"):
        args.extend(["-c", "model_reasoning_effort=" + json.dumps(effort)])
    for image in images:
        args.extend(["--image", str(image)])
    return _codex(_cli([*args, "-"], prompt, timeout))


def request(config: dict, model: str, prompt: str) -> tuple[str, dict, str]:
    """Return the original answer, reported token counts and completion status."""
    validate_model(model)
    host, timeout = config["host"], config["timeout"]
    if type(timeout) is not int or timeout < 1:
        raise ValueError("invalid model timeout")
    if host == "codex":
        return _codex_request(model, prompt, timeout, config["effort"])
    if host == "command":
        env = config["environment"]
        program = Path(env["program"])
        if not program.is_absolute() or not program.is_file():
            raise ValueError("expected an absolute adapter path")
        with program.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != env["sha256"]:
                raise _HostChanged("adapter changed")
        return _answer(_cli([str(program), model], prompt, timeout), {})
    if host != "ollama":
        raise ValueError("unknown model host")
    expected = config["environment"]["digests"].get(model)
    if not expected or _weights(timeout).get(model) != expected:
        raise _HostChanged("local model changed")
    body = dict(model=model, messages=[dict(role="user", content=prompt)], stream=False,
                keep_alive=0, options=dict(temperature=0, num_ctx=32768, num_predict=16384))
    result = _ollama("chat", body, timeout)
    message = _object(result.get("message"))
    reason = result.get("done_reason")
    _reject_tools(result)
    _reject_tools(message)
    if result.get("model") != model or message.get("role") != "assistant":
        raise ValueError("unexpected Ollama response")
    if result.get("done") is not True or reason not in ("stop", "length"):
        raise _Incomplete("incomplete Ollama response")
    usage = dict(input_tokens=result.get("prompt_eval_count"), output_tokens=result.get("eval_count"))
    return _answer(message.get("content"), usage, "ok" if reason == "stop" else "truncated")
