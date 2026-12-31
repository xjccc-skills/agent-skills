"""Check the active catalog and ChatGPT sign-in separately from real turns."""
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import bootstrap30
import hosts
import host23
from paper import decode, encode, validate_names
from transport28 import PROVIDER


class Unavailable(ValueError):
    """One model changed or lacks a required capability."""


def _environment():
    return {k: v for k, v in os.environ.items()
            if k not in ("CODEX_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_API_BASE")}


def _metadata(*args):
    with TemporaryDirectory(prefix="catalog-") as root:
        result = subprocess.run(["codex", *args], stdin=subprocess.DEVNULL, cwd=root,
                                env=_environment(), capture_output=True, encoding="utf-8", timeout=30)
    if result.returncode:
        raise ValueError("Codex metadata unavailable, check the CLI and ChatGPT sign-in")
    return result


def _version():
    login = _metadata("login", "status", "-c", PROVIDER)
    if "Logged in using ChatGPT" not in (login.stdout + login.stderr).splitlines():
        raise ValueError("R30 requires ChatGPT sign-in, API key mode is disabled")
    version = _metadata("--version").stdout.strip()
    if not version:
        raise ValueError("missing Codex version")
    return version


def _codex_catalog(selected):
    version = _version()
    raw = decode(_metadata("debug", "models", "-c", PROVIDER).stdout)
    if not isinstance(raw, dict) or not isinstance(raw.get("models"), list):
        raise ValueError("invalid Codex catalog")
    models = {}
    for item in raw["models"]:
        if (not isinstance(item, dict) or item.get("visibility") != "list"
                or (selected is not None and item.get("slug") not in selected)
                or item.get("supported_in_api") is not True):
            continue
        model = validate_names([item.get("slug")])[0]
        if model in models:
            raise ValueError("duplicate Codex identifier")
        levels = item.get("supported_reasoning_levels", [])
        if not isinstance(levels, list) or any(not isinstance(e, dict) for e in levels):
            raise ValueError("invalid effort list")
        choices = validate_names([e.get("effort") for e in levels]) if levels else []
        models[model] = dict(efforts=sorted(choices), default=item.get("default_reasoning_level"))
    validate_names(list(models))
    return version, models


def _local(selected=None):
    version = hosts.api("version")["version"]
    items = hosts.api("tags")["models"]
    if not isinstance(version, str) or not version or not isinstance(items, list):
        raise ValueError("invalid local catalog")
    models = {}
    for item in items:
        name = item.get("name") if isinstance(item, dict) else None
        if not isinstance(name, str) or (selected is not None and name not in selected):
            continue
        if ("cloud" in name.lower() or not hosts.local_weight(item)
                or not re.fullmatch("[a-f0-9]{64}", str(item.get("digest", "")))):
            continue
        info = hosts.api("show", {"model": name})
        caps = info.get("capabilities", ["completion"])
        if (hosts.local_weight(info) and isinstance(caps, list) and "completion" in caps
                and info.get("model_info", {}).get("general.architecture")):
            if name in models:
                raise Unavailable("duplicate local model")
            models[name] = dict(digest=item["digest"], tools="tools" in caps)
    return version, models


def catalog(host, selected=None):
    if host == "codex":
        return _codex_catalog(selected)
    if host == "ollama":
        return _local(selected)
    raise ValueError("unknown host")


def select(args, need_tools):
    version, current = catalog(args.host, args.models)
    models = validate_names(list(current) if args.all else args.models)
    env = dict(version=version, selected={})
    for model in models:
        if model not in current:
            raise Unavailable(f"{model} missing from {args.host} catalog")
        entry = current[model]
        if args.effort and args.effort not in entry.get("efforts", []):
            raise Unavailable(f"{model} does not advertise the requested effort")
        if need_tools and entry.get("tools") is False:
            raise Unavailable(f"{model} does not advertise tool support")
        env["selected"][model] = entry
    if args.host == "codex":
        env.update(provider=PROVIDER, auth="chatgpt")
    else:
        env["digests"] = {n: current[n]["digest"] for n in models}
    return models, env


def verify(cfg, model):
    env = cfg["environment"]
    if model not in cfg["models"] or model not in env["selected"]:
        raise ValueError("model not pinned")
    if cfg["host"] == "codex":
        if env.get("provider") != PROVIDER or env.get("auth") != "chatgpt" or _version() != env["version"]:
            raise ValueError("Codex version, provider or authentication changed")
    elif cfg["host"] == "ollama":
        version, local = _local([model])
        if version != env["version"]:
            raise ValueError("Ollama version changed")
        if local.get(model) != env["selected"][model]:
            raise Unavailable("local model or capabilities changed")
    else:
        raise ValueError("unknown host")


def _schema(task):
    """Public array shapes only. No reference values or expected edit keys."""
    def obj(fields):
        return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)

    def array(item):
        return dict(type="array", items=item)

    number, text = dict(type="integer"), dict(type="string")
    if task.startswith("next-simple"):
        body = dict(before=array(text), result=array(text), edits=array(array(dict(anyOf=[number, text]))))
    elif task.startswith("plus-review"):
        outputs = array(array(dict(anyOf=[number, dict(type="null")])))
        body = dict(before=outputs, after=outputs, history=array(number), faults=array(array(number)))
    else:
        raise ValueError("no public schema for this task")
    return obj(dict(answer=obj(body), ready=dict(type="boolean")))


def _denied(raw):
    """Act only on a terminal, explicit per-model refusal. Never persist messages."""
    for line in raw.splitlines():
        try:
            event = decode(line)
        except ValueError:
            continue
        if not isinstance(event, dict) or event.get("type") != "turn.failed":
            continue
        error = event.get("error")
        if not isinstance(error, dict):
            continue
        if error.get("code") in ("model_not_found", "unsupported_model", "model_access_denied"):
            return True
        message = str(error.get("message", "")).lower()
        if "model" in message and any(wording in message for wording in (
                "not supported when using codex with a chatgpt account", "not available for your account",
                "do not have access to model", "not supported with your account",
                "not supported for this account", "not supported for your account")):
            return True
    return False


def codex_cli(args, prompt, diag, cfg, model):
    """One ephemeral, read-only turn. Do not fall back to another provider."""
    if (cfg["host"] != "codex" or args[args.index("--model") + 1] != model
            or PROVIDER not in args or "--ignore-user-config" not in args):
        raise ValueError("invalid native command")
    with TemporaryDirectory(prefix="turn-") as root:
        settings = ["-c", 'forced_login_method="chatgpt"']
        if cfg["stage"] == "format" and cfg["arm"] == "C":
            path = Path(root) / "response.json"
            path.write_text(encode(_schema(cfg["task"])), encoding="utf-8")
            settings.extend(["--output-schema", str(path)])
        command = [*args[:-1], *settings, args[-1]]
        result = subprocess.run(command, cwd=root, input=prompt, env=_environment(), capture_output=True,
                                encoding="utf-8", timeout=hosts.TIMEOUT)
    if isinstance(result.stdout, str) and "turn.failed" in result.stdout and _denied(result.stdout):
        try:
            host23._events(result.stdout, diag)
        except host23.Rejected as error:
            if str(error) == "turn_failed" and "turn.completed" not in diag["events"]:
                raise Unavailable("model unavailable to this account") from error
            raise
    if result.returncode:
        host23._events(result.stdout, diag)
        raise host23.Rejected("cli_exit")
    return result.stdout
