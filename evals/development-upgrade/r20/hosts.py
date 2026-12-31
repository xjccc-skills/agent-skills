"""Optional local adapters. No model names, shell templates, downloads or credential handling."""
from http.client import HTTPException
import re
import subprocess
import tempfile
import urllib.request
from pathlib import Path

from paper import decode, digest, encode, validate_names

TIMEOUT = 600
COUNTERS = ("input_tokens", "output_tokens", "cached_input_tokens", "reasoning_output_tokens")


def api(route, body=None):
    # Do not route a loopback request through an environment proxy or follow redirects.
    class LocalOnly(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            raise ValueError("unexpected Ollama redirect")

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), LocalOnly())
    request = urllib.request.Request("http://127.0.0.1:11434/api/" + route,
                                     data=encode(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json"})
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            payload = decode(response.read().decode("utf-8"))
    except HTTPException as exc:
        raise OSError("incomplete local HTTP response") from exc
    if not isinstance(payload, dict) or "error" in payload:
        raise ValueError("invalid Ollama response")
    return payload


def cli(args, prompt=""):
    with tempfile.TemporaryDirectory(prefix="trial-") as path:
        result = subprocess.run(args, cwd=path, input=prompt, capture_output=True,
                                encoding="utf-8", timeout=TIMEOUT)
    if result.returncode:
        raise RuntimeError(f"CLI exit {result.returncode}")
    return result.stdout


def local_weight(item):
    return not any(item.get(k) for k in ("remote_host", "remote_model"))


def catalog(host):
    if host == "codex":
        items = decode(cli(["codex", "debug", "models"]))["models"]
        models = {m["slug"]: None for m in items
                  if m.get("visibility") == "list" and m.get("supported_in_api") is True}
        version = cli(["codex", "--version"]).strip()
    else:
        models = {}
        version = api("version")["version"]
        for item in api("tags")["models"]:
            name = item["name"]
            if "cloud" in name.lower() or not local_weight(item):
                continue
            info = api("show", {"model": name})
            if (local_weight(info) and info.get("model_info", {}).get("general.architecture")
                    and "completion" in info.get("capabilities", ["completion"])
                    and re.fullmatch("[a-f0-9]{64}", item["digest"])):
                models[name] = item["digest"]
    validate_names(list(models))
    return version, models


def counts(usage):
    data = {k: usage.get(k) for k in COUNTERS}
    if any(x is not None and (type(x) is not int or not 0 <= x < 2**63) for x in data.values()):
        raise ValueError("invalid token usage")
    for part, total in (("cached_input_tokens", "input_tokens"), ("reasoning_output_tokens", "output_tokens")):
        if data[part] is not None and data[total] is not None and data[part] > data[total]:
            raise ValueError("inconsistent token usage")
    return data


def parse_codex(raw):
    events = [decode(line) for line in raw.splitlines() if line.strip()]
    types = [event["type"] for event in events]
    if (types[:2] != ["thread.started", "turn.started"] or types[-1] != "turn.completed"
            or not events[0].get("thread_id")):
        raise ValueError("expected one completed turn")
    messages = []
    opened, closed = {}, set()
    for event in events[2:-1]:
        if event["type"] not in ("item.started", "item.updated", "item.completed"):
            raise ValueError("unexpected turn event")
        item = event["item"]
        key, kind = item["id"], item["type"]
        if (not isinstance(key, str) or not key or kind not in ("agent_message", "reasoning")
                or key in closed or opened.get(key, kind) != kind):
            raise ValueError("invalid item or non-text tool activity")
        opened[key] = kind
        if event["type"] == "item.completed":
            closed.add(key)
            if kind == "agent_message":
                messages.append(item["text"])
    if not messages or opened.keys() != closed:
        raise ValueError("unfinished response")
    return messages[-1], counts(events[-1].get("usage") or {}), "ok"


def request(config, model, prompt):
    host = config["host"]
    if host == "codex":
        args = ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config",
                "-c", "project_doc_max_bytes=0", "--skip-git-repo-check", "--sandbox", "read-only", "--model", model]
        if config["effort"]:
            args.extend(["-c", "model_reasoning_effort=" + encode(config["effort"])])
        return parse_codex(cli([*args, "-"], prompt))
    if host == "command":
        program = Path(config["environment"]["program"])
        if digest(program.read_bytes()) != config["environment"]["sha256"]:
            raise ValueError("runner changed")
        raw = cli([str(program), model], prompt)
        return raw, counts({}), "ok"
    if host != "ollama":
        raise ValueError("unknown host")
    expected = config["environment"]["digests"][model]
    if not any(m["name"] == model and local_weight(m) and m["digest"] == expected for m in api("tags")["models"]):
        raise ValueError("local weights changed")
    result = api("chat", dict(model=model, messages=[dict(role="user", content=prompt)],
                              stream=False, keep_alive=0,
                              options=dict(temperature=0, num_ctx=16384, num_predict=2048)))
    if result["model"] != model or result["done"] is not True:
        raise ValueError("incomplete Ollama response")
    usage = counts(dict(input_tokens=result.get("prompt_eval_count"), output_tokens=result.get("eval_count")))
    status = "ok" if result.get("done_reason") == "stop" else "truncated"
    return result["message"]["content"], usage, status
