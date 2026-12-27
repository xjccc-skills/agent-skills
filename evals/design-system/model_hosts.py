"""Local model clients for independent, single-turn design trials."""
import hashlib
import http.client
import json
import re
import subprocess
import tempfile
from contextlib import closing
from pathlib import Path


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


def catalog(host: str) -> tuple[str, dict[str, str | None]]:
    """List candidate models without inference or downloads."""
    models = {}
    if host == "codex":
        version = _cli(["codex", "--version"]).strip()
        for item in _models(json.loads(_cli(["codex", "debug", "models"]))):
            if item.get("visibility") == "list" and item.get("supported_in_api") is True:
                slug = validate_model(item.get("slug"))
                if slug in models:
                    raise ValueError("duplicate Codex model")
                models[slug] = None
    elif host == "ollama":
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
    if not isinstance(text, str):
        raise ValueError("missing answer text")
    counts = {key: usage.get(key) for key in ("input_tokens", "output_tokens")}
    if any(n is not None and (type(n) is not int or not 0 <= n < 2**63) for n in counts.values()):
        raise ValueError("invalid token usage")
    return text, counts, status


def _codex(raw):
    events = [_object(json.loads(line)) for line in raw.split("\n") if line.strip()]
    if (len(events) < 4 or events[0].get("type") != "thread.started" or not events[0].get("thread_id")
            or events[1].get("type") != "turn.started" or events[-1].get("type") != "turn.completed"):
        raise ValueError("expected one completed Codex turn")
    answer = None
    pending, completed = {}, set()
    for event in events[2:-1]:
        if event.get("type") not in ("item.started", "item.updated", "item.completed"):
            raise ValueError("unexpected Codex event")
        item = _object(event.get("item"))
        key, kind = item.get("id"), item.get("type")
        if (not isinstance(key, str) or not key or kind not in ("agent_message", "reasoning")
                or key in completed or pending.get(key, kind) != kind):
            raise ValueError("invalid item or tool activity")
        if event["type"] == "item.completed":
            pending.pop(key, None)
            completed.add(key)
            if kind == "agent_message":
                answer = item.get("text")
        else:
            pending[key] = kind
    if pending:
        raise ValueError("unfinished Codex item")
    return _answer(answer, _object(events[-1].get("usage", {})))


def request(config: dict, model: str, prompt: str) -> tuple[str, dict, str]:
    """Return the original answer, reported token counts and completion status."""
    validate_model(model)
    host, timeout = config["host"], config["timeout"]
    if type(timeout) is not int or timeout < 1:
        raise ValueError("invalid model timeout")
    if host == "codex":
        args = ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config",
                "--skip-git-repo-check", "--sandbox", "read-only", "--model", model,
                "-c", "project_doc_max_bytes=0", "-c", 'approval_policy="never"',
                "-c", 'web_search="disabled"', "-c", "features={shell_tool=false, unified_exec=false, "
                "apps=false, plugins=false, memories=false, hooks=false, multi_agent=false, "
                "browser_use=false, computer_use=false, image_generation=false, view_image=false, "
                "code_mode_host=false, skip_host_skill_discovery=true}"]
        if config["effort"]:
            args.extend(["-c", "model_reasoning_effort=" + json.dumps(config["effort"])])
        return _codex(_cli([*args, "-"], prompt, timeout))
    if host == "command":
        env = config["environment"]
        program = Path(env["program"])
        if not program.is_absolute() or not program.is_file():
            raise ValueError("expected an absolute adapter path")
        with program.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != env["sha256"]:
                raise ValueError("adapter changed")
        return _answer(_cli([str(program), model], prompt, timeout), {})
    if host != "ollama":
        raise ValueError("unknown model host")
    expected = config["environment"]["digests"].get(model)
    if not expected or _weights(timeout).get(model) != expected:
        raise ValueError("local model changed")
    body = dict(model=model, messages=[dict(role="user", content=prompt)], stream=False,
                keep_alive=0, options=dict(temperature=0, num_ctx=32768, num_predict=16384))
    result = _ollama("chat", body, timeout)
    message = _object(result.get("message"))
    reason = result.get("done_reason")
    if (result.get("model") != model or result.get("done") is not True or reason not in ("stop", "length")
            or message.get("role") != "assistant" or message.get("tool_calls")):
        raise ValueError("incomplete Ollama response")
    usage = dict(input_tokens=result.get("prompt_eval_count"), output_tokens=result.get("eval_count"))
    return _answer(message.get("content"), usage, "ok" if reason == "stop" else "truncated")
